import { useCallback, useEffect, useRef, useState } from 'react'

import { api } from '@/lib/api'
import { ApiError } from '@/lib/http'

export type DictationStatus = 'idle' | 'recording' | 'transcribing'

// The backend caps a clip at about two minutes of audio.
const MAX_RECORDING_MS = 90_000

function describeDictationError(caught: unknown): string {
  if (caught instanceof DOMException && caught.name === 'NotAllowedError') {
    return 'Microphone access was blocked. Allow it in your browser to dictate.'
  }
  if (caught instanceof DOMException && caught.name === 'NotFoundError') {
    return 'No microphone found.'
  }
  if (caught instanceof ApiError && caught.status === 413) {
    return 'That recording was too long. Try a shorter one.'
  }
  return "Couldn't turn that into text. Try again."
}

/** Records one clip from the mic and hands its text to `onText`. */
export function useDictation(onText: (text: string) => void) {
  const [status, setStatus] = useState<DictationStatus>('idle')
  const [error, setError] = useState<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)

  const stop = useCallback(() => {
    if (recorder.current?.state === 'recording') {
      recorder.current.stop()
    }
  }, [])

  const start = useCallback(async () => {
    setError(null)
    let mic: MediaStream
    try {
      mic = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (caught: unknown) {
      setError(describeDictationError(caught))
      return
    }
    const media = new MediaRecorder(mic)
    const chunks: Blob[] = []
    const limit = window.setTimeout(() => {
      if (media.state === 'recording') {
        media.stop()
      }
    }, MAX_RECORDING_MS)
    media.ondataavailable = (event) => {
      chunks.push(event.data)
    }
    media.onstop = async () => {
      window.clearTimeout(limit)
      mic.getTracks().forEach((track) => {
        track.stop()
      })
      recorder.current = null
      // Drop codec parameters; the backend matches on the bare media type.
      const clip = new Blob(chunks, { type: media.mimeType.split(';')[0] })
      if (clip.size === 0) {
        setStatus('idle')
        return
      }
      setStatus('transcribing')
      try {
        const { text } = await api.transcribeSpeech(clip)
        if (text) {
          onText(text)
        }
      } catch (caught: unknown) {
        setError(describeDictationError(caught))
      }
      setStatus('idle')
    }
    recorder.current = media
    media.start()
    setStatus('recording')
  }, [onText])

  // Leaving the page mid-recording frees the mic without sending anything.
  useEffect(
    () => () => {
      const current = recorder.current
      if (current?.state === 'recording') {
        current.onstop = null
        current.stop()
        current.stream.getTracks().forEach((track) => {
          track.stop()
        })
      }
    },
    [],
  )

  return { status, error, start, stop }
}
