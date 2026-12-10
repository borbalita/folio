import type { UIMessage } from 'ai'

import type { MemoryAgent, ThreadMessage } from '@/lib/api'

export type CitationData = {
  chunkId: string
  citationIndex: number
  excerpt: string | null
  // Filing passage
  ticker?: string
  companyName?: string
  form?: string
  fiscalYear?: number
  filingDate?: string
  page?: string | null
  section?: string | null
  // Mail passage; `date` is shared with news items
  from?: string
  subject?: string
  mailbox?: string
  date?: string
  // AI newsletter item; a web page uses title and url too
  title?: string
  source?: string
  url?: string
  // Only web pages carry a kind; stored item, mail and filing citations have none
  kind?: 'web'
}

export type CitationKind = 'filing' | 'mail' | 'news' | 'web'

export function citationKind(data: CitationData): CitationKind {
  if (data.kind === 'web') {
    return 'web'
  }
  if (data.url !== undefined || data.title !== undefined) {
    return 'news'
  }
  if (data.from !== undefined || data.subject !== undefined) {
    return 'mail'
  }
  return 'filing'
}

const NEWS_SOURCES: Record<string, string> = {
  tldr: 'TLDR',
  alpha_signal: 'Alpha Signal',
  demo_tensor: 'The Daily Tensor',
  demo_detective: 'AI Detective',
}

export function newsSourceName(source: string | undefined): string | null {
  if (!source) {
    return null
  }
  return NEWS_SOURCES[source] ?? source
}

export type StatusData = {
  label: string
}

/** Invoices or payment drafts an answer points at; the card loads their current state. */
export type FinanceCardData = {
  kind: 'invoices' | 'payments'
  ids: string[]
}

/** A memory the turn saved, changed or removed. */
export type MemoryChangeData = {
  action: 'saved' | 'updated' | 'removed'
  memoryId: string
  content: string
  agent: MemoryAgent | null
}

/** A memory the agent offers to save; nothing is stored until the owner clicks Save. */
export type MemorySuggestionData = {
  content: string
  agent: MemoryAgent | null
}

export type CopilotUIMessage = UIMessage<
  unknown,
  {
    citation: CitationData
    status: StatusData
    'finance-card': FinanceCardData
    memory: MemoryChangeData
    'memory-suggestion': MemorySuggestionData
  }
>

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isCitationData(value: unknown): value is CitationData {
  if (!isRecord(value)) {
    return false
  }
  if (typeof value.chunkId !== 'string') {
    return false
  }
  if (typeof value.citationIndex !== 'number') {
    return false
  }
  return value.excerpt === undefined || value.excerpt === null || typeof value.excerpt === 'string'
}

function isFinanceCardData(value: unknown): value is FinanceCardData {
  return (
    isRecord(value) &&
    (value.kind === 'invoices' || value.kind === 'payments') &&
    Array.isArray(value.ids) &&
    value.ids.every((id) => typeof id === 'string')
  )
}

const MEMORY_AGENTS: unknown[] = ['documents', 'email', 'news', 'finance']

function isMemoryAgent(value: unknown): value is MemoryAgent | null {
  return value === null || MEMORY_AGENTS.includes(value)
}

function isMemoryChangeData(value: unknown): value is MemoryChangeData {
  return (
    isRecord(value) &&
    (value.action === 'saved' || value.action === 'updated' || value.action === 'removed') &&
    typeof value.memoryId === 'string' &&
    typeof value.content === 'string' &&
    isMemoryAgent(value.agent)
  )
}

function isMemorySuggestionData(value: unknown): value is MemorySuggestionData {
  return isRecord(value) && typeof value.content === 'string' && isMemoryAgent(value.agent)
}

function messagePartsFromMessage(message: unknown): CopilotUIMessage['parts'] {
  if (!isRecord(message)) {
    return [{ type: 'text', text: '' }]
  }

  const parts = message.parts
  if (Array.isArray(parts)) {
    const kept: CopilotUIMessage['parts'] = []
    for (const part of parts) {
      if (isRecord(part) && part.type === 'text' && typeof part.text === 'string') {
        kept.push({ type: 'text', text: part.text })
      }
      if (isRecord(part) && part.type === 'data-citation' && isCitationData(part.data)) {
        kept.push({ type: 'data-citation', data: part.data })
      }
      if (isRecord(part) && part.type === 'data-finance-card' && isFinanceCardData(part.data)) {
        kept.push({ type: 'data-finance-card', data: part.data })
      }
      if (isRecord(part) && part.type === 'data-memory' && isMemoryChangeData(part.data)) {
        kept.push({ type: 'data-memory', data: part.data })
      }
      if (
        isRecord(part) &&
        part.type === 'data-memory-suggestion' &&
        isMemorySuggestionData(part.data)
      ) {
        kept.push({ type: 'data-memory-suggestion', data: part.data })
      }
    }
    if (kept.length > 0) {
      return kept
    }
  }

  if (typeof message.content === 'string') {
    return [{ type: 'text', text: message.content }]
  }

  return [{ type: 'text', text: '' }]
}

function roleFrom(row: ThreadMessage, message: unknown): CopilotUIMessage['role'] {
  if (
    isRecord(message) &&
    (message.role === 'user' || message.role === 'assistant' || message.role === 'system')
  ) {
    return message.role
  }
  return row.role
}

/** Unwrap stored chat_messages rows into AI SDK UIMessage values. */
export function toUIMessages(rows: ThreadMessage[]): CopilotUIMessage[] {
  return rows.map((row) => {
    const raw = row.message
    const id = isRecord(raw) && typeof raw.id === 'string' && raw.id ? raw.id : row.id
    return {
      id,
      role: roleFrom(row, raw),
      parts: messagePartsFromMessage(raw),
    }
  })
}

export function textOf(message: CopilotUIMessage): string {
  return message.parts
    .filter((part) => part.type === 'text')
    .map((part) => part.text)
    .join('')
}

export function citationsOf(message: CopilotUIMessage): CitationData[] {
  return message.parts
    .filter((part) => part.type === 'data-citation')
    .map((part) => part.data)
}

export function financeCardsOf(message: CopilotUIMessage): FinanceCardData[] {
  return message.parts
    .filter((part) => part.type === 'data-finance-card')
    .map((part) => part.data)
}

export function memoryChangesOf(message: CopilotUIMessage): MemoryChangeData[] {
  return message.parts.filter((part) => part.type === 'data-memory').map((part) => part.data)
}

export function memorySuggestionsOf(message: CopilotUIMessage): MemorySuggestionData[] {
  return message.parts
    .filter((part) => part.type === 'data-memory-suggestion')
    .map((part) => part.data)
}

function webHost(url: string | undefined): string | null {
  try {
    return new URL(url ?? '').hostname.replace(/^www\./, '')
  } catch {
    return null
  }
}

export function citationLabel(data: CitationData): string {
  const kind = citationKind(data)
  if (kind === 'web') {
    const host = webHost(data.url)
    return host ? `Web · ${host}` : `Web ${data.citationIndex}`
  }
  if (kind === 'news') {
    return newsSourceName(data.source) ?? `Source ${data.citationIndex}`
  }
  if (kind === 'mail') {
    return data.from?.trim() || `Source ${data.citationIndex}`
  }
  const ticker = data.ticker?.trim()
  const form = data.form?.trim()
  if (ticker && form) {
    return `${ticker} ${form}`
  }
  if (ticker) {
    return ticker
  }
  if (form) {
    return form
  }
  return `Source ${data.citationIndex}`
}
