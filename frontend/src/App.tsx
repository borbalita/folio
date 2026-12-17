import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { AgentRoute } from '@/components/auth/AgentRoute'
import { MeGate } from '@/components/auth/MeGate'
import { ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { AuthProvider } from '@/lib/auth'
import { ChatEmptyState } from '@/pages/chat/ChatEmptyState'
import { ChatPage } from '@/pages/chat/ChatPage'
import { ChatThreadPage } from '@/pages/chat/ChatThreadPage'
import { LegacyChatRedirect } from '@/pages/chat/LegacyChatRedirect'
import { LegacyInvoiceRedirect } from '@/pages/email/LegacyInvoiceRedirect'
import { AccountsPage } from '@/pages/finance/AccountsPage'
import { BankCallbackPage } from '@/pages/finance/BankCallbackPage'
import { FinanceChatEmpty, FinanceChatPage } from '@/pages/finance/FinanceChatPage'
import { DemoPresenterPage } from '@/pages/finance/DemoPresenterPage'
import { FinanceLayout } from '@/pages/finance/FinanceLayout'
import { InvoicePage } from '@/pages/finance/InvoicePage'
import { InvoicesPage } from '@/pages/finance/InvoicesPage'
import { PaymentsPage } from '@/pages/finance/PaymentsPage'
import { TransactionsPage } from '@/pages/finance/TransactionsPage'
import { NewsDashboard } from '@/pages/news/NewsDashboard'
import { PrivacyPage } from '@/pages/legal/PrivacyPage'
import { LoginPage } from '@/pages/login/LoginPage'
import { MemoriesPage } from '@/pages/memories/MemoriesPage'
import { NotFoundPage } from '@/pages/not-found/NotFoundPage'
import { PhonePage } from '@/pages/phone/PhonePage'
import { AgentPickerPage } from '@/pages/picker/AgentPickerPage'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<MeGate />}>
              <Route path="/" element={<AgentPickerPage />} />
              <Route path="/memories" element={<MemoriesPage />} />
              <Route
                path="/documents"
                element={<ChatPage key="documents" agentName="documents" />}
              >
                <Route index element={<ChatEmptyState />} />
                <Route path=":threadId" element={<ChatThreadPage />} />
              </Route>
              <Route element={<AgentRoute agent="email" />}>
                <Route path="/email" element={<ChatPage key="email" agentName="email" />}>
                  <Route index element={<ChatEmptyState />} />
                  <Route path=":threadId" element={<ChatThreadPage />} />
                </Route>
              </Route>
              <Route path="/email/invoices/:emailId" element={<LegacyInvoiceRedirect />} />
              <Route element={<AgentRoute agent="news" />}>
                <Route path="/news" element={<ChatPage key="news" agentName="news" />}>
                  <Route index element={<NewsDashboard />} />
                  <Route path=":threadId" element={<ChatThreadPage />} />
                </Route>
              </Route>
              <Route element={<AgentRoute agent="finance" />}>
                <Route path="/finance/demo" element={<DemoPresenterPage />} />
                <Route path="/finance" element={<FinanceLayout />}>
                  <Route index element={<Navigate to="invoices" replace />} />
                  <Route path="invoices" element={<InvoicesPage />} />
                  <Route path="invoices/:emailId" element={<InvoicePage />} />
                  <Route path="payments" element={<PaymentsPage />} />
                  <Route path="transactions" element={<TransactionsPage />} />
                  <Route path="accounts" element={<AccountsPage />} />
                  <Route path="accounts/callback" element={<BankCallbackPage />} />
                  <Route path="chat" element={<FinanceChatPage />}>
                    <Route index element={<FinanceChatEmpty />} />
                    <Route path=":threadId" element={<ChatThreadPage />} />
                  </Route>
                </Route>
              </Route>
              <Route element={<AgentRoute agent="phone" />}>
                <Route path="/phone" element={<PhonePage />} />
              </Route>
              <Route path="/chat" element={<LegacyChatRedirect />} />
              <Route path="/chat/:threadId" element={<LegacyChatRedirect />} />
            </Route>
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
