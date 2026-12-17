import { http } from '@/lib/http'

export type AgentName = 'documents' | 'email' | 'finance' | 'news' | 'phone'

export interface Thread {
  id: string
  title: string
  agent: AgentName
  createdAt: string
  updatedAt: string
}

export interface ThreadMessage {
  id: string
  role: 'user' | 'assistant'
  /** AI SDK-compatible message JSON, stored as-is by the backend. */
  message: unknown
  sequenceNumber: number
  createdAt: string
}

export interface NewsStoryLink {
  source: string
  name: string
  url: string
}

export interface NewsStory {
  /** Stable across rebuilds: the first item's email and position. */
  key: string
  title: string
  /** Empty when no newsletter gave one. */
  blurb: string
  badges: ('big' | 'security')[]
  links: NewsStoryLink[]
  items: { emailId: string; position: number }[]
  /** Set when a Telegram message was written for the story. */
  explanation: string | null
}

export interface NewsDay {
  /** `YYYY-MM-DD` */
  date: string
  stories: NewsStory[]
}

export interface NewsStoriesPage {
  days: NewsDay[]
  /** Pass as `before` for the next older page; null when nothing is older. */
  nextBefore: string | null
}

export interface PhonePersona {
  id: string
  name: string
  description: string
  /** False for personas listed as coming soon. */
  available: boolean
}

export interface PhoneSession {
  /** Short-lived OpenAI Realtime client secret for this one call. */
  secret: string
  expiresAt: number
  maxSeconds: number
}

export interface Me {
  id: string
  email: string
  agents: AgentName[]
}

export interface InvoiceSummary {
  id: string
  from: string
  subject: string
  sentAt: string
}

export interface InvoiceAttachment {
  id: string
  filename: string
  sizeBytes: number
  /** Set when ingest kept only the metadata, e.g. `too_large`. */
  skippedReason: string | null
}

export type InvoiceStatus = 'open' | 'needs_info' | 'paid'

/** What the app shows: an open invoice whose approved payment is on its way is pending. */
export type DisplayStatus = InvoiceStatus | 'pending'

/** One invoice extracted from an email. `amount` is a decimal string, dates are `YYYY-MM-DD`. */
export interface Invoice {
  id: string
  emailId: string
  attachmentId: string | null
  payee: string | null
  iban: string | null
  bic: string | null
  amount: string | null
  currency: string | null
  invoiceNumber: string | null
  reference: string | null
  invoiceDate: string | null
  dueDate: string | null
  status: InvoiceStatus
  /** Names of the failed checks, e.g. `invalid_iban`. */
  issues: string[]
  paidAt: string | null
  /**
   * `owner` when marked by hand, `match` when a bank transaction is linked,
   * `invoice` when the invoice itself says it is paid.
   */
  paidBy: string | null
  /** Open, with a payment approved in the last 5 days whose debit hasn't arrived yet. */
  paymentPending: boolean
  /** The linked payment, set when `paidBy` is `match`. */
  match: InvoiceMatch | null
  /** Possible payments for the owner to confirm or reject. */
  suggestions: InvoiceMatch[]
}

export type MatchSignal = 'amount' | 'iban' | 'reference' | 'name'

/** A bank transaction linked to, or suggested for, an invoice. `amount` is signed. */
export interface InvoiceMatch {
  id: string
  /** `auto` when the rules linked it, `owner` when confirmed by hand. */
  source: 'auto' | 'owner'
  signals: MatchSignal[]
  transaction: {
    id: string
    date: string
    bank: BankName | DemoBankName
    counterparty: string | null
    amount: string
    currency: string
  }
}

export interface InvoiceRow extends Invoice {
  email: InvoiceSummary
}

export type InvoiceField =
  | 'payee'
  | 'iban'
  | 'bic'
  | 'amount'
  | 'currency'
  | 'invoiceNumber'
  | 'reference'
  | 'invoiceDate'
  | 'dueDate'

/** Only the fields sent change; null clears one. */
export type InvoiceEdit = Partial<Record<InvoiceField, string | null>>

export interface InvoiceDetail extends InvoiceSummary {
  body: string
  attachments: InvoiceAttachment[]
  invoices: Invoice[]
}

/** Banks the app connects to through Enable Banking. */
export type BankName = 'N26' | 'ING' | 'PayPal'

/** The demo user's fictional banks: fixture data that can't be connected. */
export type DemoBankName = 'Spreeufer Bank' | 'Kiez Direkt' | 'TalerPay'

export type PaymentDraftStatus = 'draft' | 'approved' | 'completed' | 'cancelled'

/** A payment prepared for an invoice; payee, IBAN, amount and reference are frozen on approval. */
export interface PaymentDraft {
  id: string
  invoiceId: string
  emailId: string
  attachmentId: string | null
  payee: string
  iban: string
  bic: string | null
  amount: string
  currency: string
  reference: string | null
  status: PaymentDraftStatus
}

/** The fields the owner corrected before approving; the invoice takes them too. */
export type PaymentCorrection = Partial<
  Pick<PaymentDraft, 'payee' | 'iban' | 'bic' | 'amount' | 'reference'>
>

export interface ApprovedPayment extends PaymentDraft {
  /** The EPC069-12 text the QR code carries. */
  payload: string
  /** The QR code as an SVG data URI. */
  qr: string
}

export interface PaymentDraftsResult {
  drafts: PaymentDraft[]
  skipped: { invoiceId: string; reason: string }[]
}

export interface BankAccount {
  id: string
  name: string | null
  ibanMasked: string | null
  currency: string | null
}

export type ConnectionStatus = 'active' | 'expiring' | 'expired'

interface BankConnectionBase {
  connected: boolean
  validUntil: string | null
  /** Null when the bank was never connected. */
  status: ConnectionStatus | null
  accounts: BankAccount[]
}

export type BankConnection = BankConnectionBase &
  ({ bank: BankName; connectable: true } | { bank: DemoBankName; connectable: false })

export type CategoryKey =
  | 'vacation'
  | 'work'
  | 'sports'
  | 'concerts'
  | 'presents'
  | 'shopping'
  | 'regular'
  | 'not_spending'

export type CategorySource = 'rule' | 'trip' | 'merchant' | 'ai' | 'owner'

export type ExpenseTab = 'personal' | 'work' | 'not_counted'

export interface ExpenseLabel {
  id: string
  name: string
}

export interface Expense {
  id: string
  /** Booking day, `YYYY-MM-DD`. */
  date: string
  bank: BankName
  accountName: string | null
  counterparty: string | null
  remittance: string | null
  /** Signed decimal string; negative, since only debits are expenses. */
  amount: string
  currency: string
  category: CategoryKey | null
  categorySource: CategorySource | null
  needsReview: boolean
  tripId: string | null
  labels: ExpenseLabel[]
}

export interface ExpenseMonth {
  /** `YYYY-MM` */
  month: string
  tab: ExpenseTab
  rows: Expense[]
  /** Positive decimal strings from here on. */
  total: string
  categories: { category: CategoryKey | null; total: string }[]
  labels: { name: string; total: string }[]
}

export interface ExpenseCorrection {
  ids: string[]
  category?: CategoryKey
  addLabels?: string[]
  removeLabels?: string[]
}

export interface Trip {
  id: string
  name: string
  /** `YYYY-MM-DD` */
  startDate: string
  endDate: string
  /** Decimal string, or null when no budget is set. */
  budget: string | null
}

export type TripInput = Omit<Trip, 'id'>

export interface TripWithSpend extends Trip {
  /** Positive decimal string: the trip's linked expenses, money moves left out. */
  spent: string
}

export interface BankSyncCounts {
  accounts: number
  fetched: number
  added: number
  skipped: number
  unparsed: number
}

export type DemoInvoiceKind = 'normal' | 'already_paid' | 'online_only' | 'random'

export interface DemoSendResult {
  sent: { kind: Exclude<DemoInvoiceKind, 'random'>; vendor: string; number: string; amount: string }
  invoices: Invoice[]
  failures: number
  error: string | null
}

export interface DemoPayment {
  id: string
  invoiceId: string
  payee: string
  amount: string
  currency: string
  reference: string | null
  approvedAt: string | null
}

export interface DemoBookResult {
  booked: boolean
  paymentStatus: PaymentDraftStatus
  invoiceStatus: InvoiceStatus | null
}

export interface DemoNewsSummaryResult {
  sent: boolean
  headline: string
}

/** The four chat agents; a memory tagged with one reaches only that agent. */
export type MemoryAgent = 'documents' | 'email' | 'news' | 'finance'

/** Something the owner asked the agents to remember; `agent` null means every agent. */
export interface Memory {
  id: string
  content: string
  agent: MemoryAgent | null
  createdAt: string
  updatedAt: string
}

/** Product-level API calls. Auth and error handling live in the http client. */
export const api = {
  getMe: () => http.get<Me>('/me'),

  listThreads: (agent: AgentName) => http.get<Thread[]>(`/threads?agent=${agent}`),

  createThread: (agent: AgentName, title?: string, storyItems?: NewsStory['items']) =>
    http.post<Thread>('/threads', {
      agent,
      ...(title ? { title } : {}),
      ...(storyItems
        ? {
            story_items: storyItems.map((item) => ({
              email_id: item.emailId,
              position: item.position,
            })),
          }
        : {}),
    }),

  listNewsStories: (params: { before?: string; only?: 'big' | 'security' }) => {
    const query = new URLSearchParams()
    if (params.before) {
      query.set('before', params.before)
    }
    if (params.only) {
      query.set('only', params.only)
    }
    return http.get<NewsStoriesPage>(`/news/stories?${query.toString()}`)
  },

  listPhonePersonas: () => http.get<PhonePersona[]>('/phone/personas'),

  createPhoneSession: (persona: string) =>
    http.post<PhoneSession>('/phone/session', { persona }),

  transcribeSpeech: (clip: Blob) =>
    http.post<{ text: string }>('/speech/transcribe', clip, { timeoutMs: 60_000 }),

  createVoiceSession: () => http.post<PhoneSession>('/speech/voice-session'),

  getMessages: (threadId: string) => http.get<ThreadMessage[]>(`/threads/${threadId}/messages`),

  listInvoices: () => http.get<InvoiceRow[]>('/finance/invoices'),

  updateInvoice: (invoiceId: string, edit: InvoiceEdit) =>
    http.patch<Invoice>(`/finance/invoices/items/${invoiceId}`, edit),

  setInvoicesPaid: (ids: string[], paid: boolean) =>
    http.post<Invoice[]>('/finance/invoices/items/paid', { ids, paid }),

  getInvoice: (emailId: string) => http.get<InvoiceDetail>(`/finance/invoices/${emailId}`),

  confirmMatch: (matchId: string) => http.post<Invoice>(`/finance/matches/${matchId}/confirm`),

  rejectMatch: (matchId: string) => http.post<Invoice>(`/finance/matches/${matchId}/reject`),

  createPaymentDrafts: (invoiceIds: string[]) =>
    http.post<PaymentDraftsResult>('/finance/payment-drafts', { invoiceIds }),

  getPaymentDrafts: (ids: string[]) =>
    http.get<PaymentDraft[]>(
      `/finance/payment-drafts?${ids.map((id) => `ids=${encodeURIComponent(id)}`).join('&')}`,
    ),

  approvePaymentDraft: (id: string, correction: PaymentCorrection) =>
    http.post<ApprovedPayment>(`/finance/payment-drafts/${id}/approve`, correction),

  cancelPaymentDraft: (id: string) =>
    http.post<PaymentDraft>(`/finance/payment-drafts/${id}/cancel`),

  listBankConnections: () => http.get<BankConnection[]>('/finance/bank-connections'),

  startBankConnection: (bank: BankName) =>
    http.post<{ url: string }>(`/finance/bank-connections/${bank}/start`),

  completeBankConnection: (code: string, state: string) =>
    http.post<BankConnection[]>('/finance/bank-connections/callback', { code, state }),

  syncBanks: () => http.post<BankSyncCounts>('/finance/bank-sync'),

  listExpenses: (month: string, tab: ExpenseTab) =>
    http.get<ExpenseMonth>(`/finance/expenses?month=${month}&tab=${tab}`),

  correctExpenses: (correction: ExpenseCorrection) =>
    http.patch<Expense[]>('/finance/expenses', correction),

  listLabels: () => http.get<ExpenseLabel[]>('/finance/labels'),

  createLabel: (name: string) => http.post<ExpenseLabel>('/finance/labels', { name }),

  listTrips: () => http.get<TripWithSpend[]>('/finance/trips'),

  listTripExpenses: (id: string) => http.get<Expense[]>(`/finance/trips/${id}/expenses`),

  createTrip: (trip: TripInput) => http.post<Trip>('/finance/trips', trip),

  updateTrip: (id: string, trip: TripInput) => http.patch<Trip>(`/finance/trips/${id}`, trip),

  deleteTrip: (id: string) => http.delete<null>(`/finance/trips/${id}`),

  getAttachment: (attachmentId: string) => http.getBlob(`/finance/attachments/${attachmentId}`),

  sendDemoInvoice: (kind: DemoInvoiceKind) =>
    http.post<DemoSendResult>('/finance/demo/invoices', { kind }, { timeoutMs: 90_000 }),

  listDemoPayments: () => http.get<DemoPayment[]>('/finance/demo/payments'),

  bookDemoPayment: (id: string) => http.post<DemoBookResult>(`/finance/demo/payments/${id}/book`),

  sendDemoNewsSummary: () =>
    http.post<DemoNewsSummaryResult>('/finance/demo/news-summary', undefined, { timeoutMs: 60_000 }),

  listMemories: () => http.get<Memory[]>('/memories'),

  createMemory: (content: string, agent: MemoryAgent | null) =>
    http.post<Memory>('/memories', { content, agent }),

  updateMemory: (id: string, edit: { content?: string; agent?: MemoryAgent | null }) =>
    http.patch<Memory>(`/memories/${id}`, edit),

  deleteMemory: (id: string) => http.delete<void>(`/memories/${id}`),

  resetDemo: () => http.post<Record<string, number>>('/finance/demo/reset', undefined, { timeoutMs: 60_000 }),
}
