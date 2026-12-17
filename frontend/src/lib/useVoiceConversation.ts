import { useCallback, useEffect, useRef, useState } from 'react'

import { api } from '@/lib/api'
import { ApiError, describeApiError } from '@/lib/http'

const REALTIME_CALLS_URL = 'https://api.openai.com/v1/realtime/calls'

export type VoiceStatus = 'off' | 'connecting' | 'listening' | 'hearing' | 'speaking'

interface Connection {
  pc: RTCPeerConnection
  mic: MediaStream
  audio: HTMLAudioElement
  channel: RTCDataChannel
}

/** The Realtime server events this hook reads; everything else is ignored. */
type ServerEvent =
  | { type: 'input_audio_buffer.speech_started' }
  | { type: 'input_audio_buffer.speech_stopped' }
  | { type: 'conversation.item.input_audio_transcription.completed'; transcript: string }
  | { type: 'output_audio_buffer.started' }
  | { type: 'output_audio_buffer.stopped' }
  | { type: 'output_audio_buffer.cleared' }
  | { type: 'error'; error: { message: string } }

function describeStartError(caught: unknown): string {
  if (caught instanceof DOMException && caught.name === 'NotAllowedError') {
    return 'Microphone access was blocked. Allow it in your browser to talk.'
  }
  if (caught instanceof DOMException && caught.name === 'NotFoundError') {
    return 'No microphone found.'
  }
  if (caught instanceof ApiError && caught.status === 429) {
    return "That's a lot of voice conversations for one hour. Try again later."
  }
  if (caught instanceof ApiError) {
    return describeApiError(caught)
  }
  return "Voice mode couldn't connect. Try again in a moment."
}

/** Markdown, citation marks and links read badly aloud. */
export function speakable(markdown: string): string {
  return markdown
    .replace(/\[(\d+)\]/g, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/```[\s\S]*?```/g, '')
    .replace(/[*_`#>|]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

/**
 * Conversation mode for a chat: OpenAI Realtime hears each turn and transcribes it, the chat
 * agent answers through `onUserTurn`, and `speak` reads the answer aloud. The Realtime model
 * never answers by itself.
 */
export function useVoiceConversation(onUserTurn: (text: string) => void) {
  const [status, setStatus] = useState<VoiceStatus>('off')
  const [error, setError] = useState<string | null>(null)
  const [maxSeconds, setMaxSeconds] = useState<number | null>(null)
  const connection = useRef<Connection | null>(null)
  // Bumped by every start and stop, so a start still awaiting knows it was cancelled.
  const attempt = useRef(0)

  const stop = useCallback(() => {
    attempt.current += 1
    const current = connection.current
    connection.current = null
    if (current) {
      current.pc.close()
      current.mic.getTracks().forEach((track) => {
        track.stop()
      })
      current.audio.srcObject = null
    }
    setStatus('off')
    setMaxSeconds(null)
  }, [])

  const handleEvent = useCallback(
    (event: ServerEvent) => {
      switch (event.type) {
        case 'input_audio_buffer.speech_started':
          setStatus('hearing')
          break
        case 'input_audio_buffer.speech_stopped':
          setStatus('listening')
          break
        case 'conversation.item.input_audio_transcription.completed': {
          const text = event.transcript.trim()
          if (text) {
            onUserTurn(text)
          }
          break
        }
        case 'output_audio_buffer.started':
          setStatus('speaking')
          break
        case 'output_audio_buffer.stopped':
        case 'output_audio_buffer.cleared':
          setStatus((previous) => (previous === 'speaking' ? 'listening' : previous))
          break
        case 'error':
          setError(event.error.message)
          break
      }
    },
    [onUserTurn],
  )
  // The data channel keeps the handler it was given; this lets it see the latest one.
  const handler = useRef(handleEvent)
  useEffect(() => {
    handler.current = handleEvent
  }, [handleEvent])

  const start = useCallback(async () => {
    const mine = ++attempt.current
    setStatus('connecting')
    setError(null)
    let mic: MediaStream | null = null
    try {
      mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true } })
      const session = await api.createVoiceSession()
      if (attempt.current !== mine) {
        mic.getTracks().forEach((track) => {
          track.stop()
        })
        return
      }

      const pc = new RTCPeerConnection()
      const audio = new Audio()
      audio.autoplay = true
      pc.ontrack = (event) => {
        audio.srcObject = event.streams[0] ?? null
      }
      mic.getTracks().forEach((track) => {
        pc.addTrack(track, mic as MediaStream)
      })
      const channel = pc.createDataChannel('oai-events')
      connection.current = { pc, mic, audio, channel }
      channel.onopen = () => {
        setStatus('listening')
      }
      channel.onmessage = (message: MessageEvent<string>) => {
        handler.current(JSON.parse(message.data) as ServerEvent)
      }
      pc.onconnectionstatechange = () => {
        if (pc.connectionState === 'failed') {
          setError('Voice mode lost its connection.')
          stop()
        }
      }

      const offer = await pc.createOffer()
      await pc.setLocalDescription(offer)
      const response = await fetch(REALTIME_CALLS_URL, {
        method: 'POST',
        body: offer.sdp,
        headers: { Authorization: `Bearer ${session.secret}`, 'Content-Type': 'application/sdp' },
      })
      if (!response.ok) {
        throw new Error(`Realtime connection failed: ${response.status}`)
      }
      if (attempt.current !== mine) {
        return
      }
      await pc.setRemoteDescription({ type: 'answer', sdp: await response.text() })
      setMaxSeconds(session.maxSeconds)
    } catch (caught: unknown) {
      if (attempt.current !== mine) {
        mic?.getTracks().forEach((track) => {
          track.stop()
        })
        return
      }
      if (!connection.current) {
        mic?.getTracks().forEach((track) => {
          track.stop()
        })
      }
      setError(describeStartError(caught))
      stop()
    }
  }, [stop])

  const speak = useCallback((markdown: string) => {
    const channel = connection.current?.channel
    const text = speakable(markdown)
    if (channel?.readyState !== 'open' || !text) {
      return
    }
    // Out of band: the answer is read once and kept out of the voice model's own conversation.
    channel.send(
      JSON.stringify({
        type: 'response.create',
        response: {
          conversation: 'none',
          output_modalities: ['audio'],
          instructions: 'Read the user message aloud exactly as written. Add nothing.',
          input: [{ type: 'message', role: 'user', content: [{ type: 'input_text', text }] }],
        },
      }),
    )
  }, [])

  // maxSeconds is set once per connection, so the limit counts from when it connected.
  useEffect(() => {
    if (maxSeconds === null) {
      return
    }
    const timeout = window.setTimeout(stop, maxSeconds * 1000)
    return () => {
      window.clearTimeout(timeout)
    }
  }, [maxSeconds, stop])

  // Leaving the chat ends voice mode and frees the mic.
  useEffect(() => stop, [stop])

  return { status, error, start, stop, speak }
}
