import { AudioLines, LoaderCircle, Mic, Square } from 'lucide-react'
import { type FormEvent, type KeyboardEvent, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { useDictation } from '@/lib/useDictation'
import type { VoiceStatus } from '@/lib/useVoiceConversation'

interface ChatInputProps {
  disabled: boolean
  placeholder: string
  onSend: (text: string) => void
  /** Conversation mode, for users allowed to use it. */
  voice?: { status: VoiceStatus; error: string | null; onToggle: () => void }
}

const VOICE_LABELS: Record<Exclude<VoiceStatus, 'off'>, string> = {
  connecting: 'Connecting…',
  listening: 'Listening. Just talk.',
  hearing: 'Hearing you…',
  speaking: 'Speaking…',
}

export function ChatInput({ disabled, placeholder, onSend, voice }: ChatInputProps) {
  const [input, setInput] = useState('')
  const dictation = useDictation((text) => {
    setInput((previous) => (previous.trim() ? `${previous.trimEnd()} ${text}` : text))
  })
  const recording = dictation.status === 'recording'
  const transcribing = dictation.status === 'transcribing'
  const voiceOn = voice !== undefined && voice.status !== 'off'

  function submit() {
    const text = input.trim()
    if (!text || disabled) {
      return
    }
    onSend(text)
    setInput('')
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    submit()
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <form className="border-t p-3" onSubmit={onSubmit}>
      <div className="mx-auto flex max-w-2xl items-end gap-2">
        <Textarea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={onKeyDown}
          disabled={disabled}
          placeholder={placeholder}
          rows={2}
          className="min-h-10 resize-none"
        />
        <Button
          type="button"
          variant={recording ? 'destructive' : 'outline'}
          size="icon"
          disabled={disabled || transcribing || voiceOn}
          onClick={recording ? dictation.stop : () => void dictation.start()}
          aria-label={recording ? 'Stop dictating' : transcribing ? 'Transcribing' : 'Dictate'}
          title={recording ? 'Stop dictating' : 'Dictate'}
        >
          {transcribing ? (
            <LoaderCircle className="animate-spin motion-reduce:animate-none" />
          ) : recording ? (
            <Square />
          ) : (
            <Mic />
          )}
        </Button>
        {voice ? (
          <Button
            type="button"
            variant={voiceOn ? 'default' : 'outline'}
            size="icon"
            disabled={recording || transcribing}
            onClick={voice.onToggle}
            aria-pressed={voiceOn}
            aria-label={voiceOn ? 'End conversation mode' : 'Conversation mode'}
            title={voiceOn ? 'End conversation mode' : 'Conversation mode: talk, hear the answers'}
          >
            <AudioLines />
          </Button>
        ) : null}
        <Button type="submit" disabled={disabled || recording || transcribing || input.trim() === ''}>
          Send
        </Button>
      </div>
      {voiceOn ? (
        <p className="mx-auto mt-2 max-w-2xl text-sm text-muted-foreground" aria-live="polite">
          {VOICE_LABELS[voice.status as Exclude<VoiceStatus, 'off'>]}
        </p>
      ) : null}
      {voice?.error ? (
        <p className="mx-auto mt-2 max-w-2xl text-sm text-destructive" role="alert">
          {voice.error}
        </p>
      ) : null}
      {dictation.error ? (
        <p className="mx-auto mt-2 max-w-2xl text-sm text-destructive" role="alert">
          {dictation.error}
        </p>
      ) : null}
    </form>
  )
}
