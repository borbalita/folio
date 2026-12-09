import { LoaderCircle, Mic, Square } from 'lucide-react'
import { type FormEvent, type KeyboardEvent, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { useDictation } from '@/lib/useDictation'

interface ChatInputProps {
  disabled: boolean
  placeholder: string
  onSend: (text: string) => void
}

export function ChatInput({ disabled, placeholder, onSend }: ChatInputProps) {
  const [input, setInput] = useState('')
  const dictation = useDictation((text) => {
    setInput((previous) => (previous.trim() ? `${previous.trimEnd()} ${text}` : text))
  })
  const recording = dictation.status === 'recording'
  const transcribing = dictation.status === 'transcribing'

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
          disabled={disabled || transcribing}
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
        <Button type="submit" disabled={disabled || recording || transcribing || input.trim() === ''}>
          Send
        </Button>
      </div>
      {dictation.error ? (
        <p className="mx-auto mt-2 max-w-2xl text-sm text-destructive" role="alert">
          {dictation.error}
        </p>
      ) : null}
    </form>
  )
}
