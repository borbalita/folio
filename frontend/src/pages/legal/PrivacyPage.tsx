import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { LegalLinks } from '@/components/LegalLinks'
import { ThemeToggle } from '@/components/ThemeToggle'
import { CONTACT_EMAIL } from '@/lib/legal'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-heading text-base font-semibold">{title}</h2>
      {children}
    </section>
  )
}

function Mail() {
  return (
    <a href={`mailto:${CONTACT_EMAIL}`} className="underline underline-offset-2">
      {CONTACT_EMAIL}
    </a>
  )
}

export function PrivacyPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between px-4 py-3 sm:px-6">
        <Link to="/" className="text-sm font-medium hover:underline">
          Borbfolio
        </Link>
        <ThemeToggle />
      </header>
      <main className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-4 pt-4 pb-16 text-sm leading-relaxed sm:px-6">
        <div className="flex flex-col gap-1">
          <h1 className="font-heading text-2xl font-semibold tracking-tight">Privacy</h1>
          <p className="text-muted-foreground">Last updated: 17 December 2026</p>
        </div>

        <Section title="1. Controller">
          <p>
            Borbála Tasnádi, Buttmannstr. 2, 13357 Berlin, Germany. Email: <Mail />
          </p>
        </Section>

        <Section title="2. What Borbfolio is">
          <p>
            Borbfolio is a personal project. It holds only my own data: my own emails and my
            own bank and PayPal transactions. It is not offered to the public, and there is
            no sign-up.
          </p>
          <p>
            For demonstrations, a separate demo account shows invented data only: fictional
            vendors, invoices, transactions and newsletters. No real person's data is in it.
          </p>
          <p>
            The Phone page lets the demo account talk out loud with a fictional persona. It
            asks for microphone access only when you answer a call, and what you say goes to
            OpenAI for that call only (see section 5). Nothing from the call is stored by
            Borbfolio, so avoid sharing personal details in it. The doctor persona asks how
            you have been feeling; please don't share real health information with it.
          </p>
          <p>
            Every chat has a microphone button for dictating a question. It asks for
            microphone access only when you press it. The recording goes to OpenAI to be
            turned into text, which lands in the message box for you to edit before sending.
            Borbfolio does not store the recording.
          </p>
          <p>
            The demo account can also switch a chat to conversation mode: you talk, the
            assistant answers in the chat as usual, and the answer is read out loud. While it is
            on, the microphone stays open and your voice goes to OpenAI to be turned into text;
            the answers go back to OpenAI to be spoken. Your spoken questions are saved in the
            chat like typed ones; the audio is not stored by Borbfolio.
          </p>
          <p>
            The chats remember. With each new message, the earlier messages of the same
            chat go to OpenAI too, so a follow-up question makes sense. When you ask an
            assistant to remember something, or click Save on a memory it suggests, that
            short note is stored in Supabase and sent to OpenAI with every chat message, so
            every assistant (or the one it is tagged for) can use it. Nothing is remembered
            unless you ask or click Save. You can see, edit and delete every memory on the
            Memories page (/memories), and they are deleted together with the account.
          </p>
          <p>
            Emails in my mailbox naturally contain the names and addresses of the people and
            companies who wrote to me. They are stored only so that I can search my own mail
            and keep track of my own invoices, and are never used for anything else.
          </p>
        </Section>

        <Section title="3. Visiting this site">
          <p>
            The app runs on Railway. When you open it, the hosting provider processes
            technically necessary data, in particular your IP address, the time of access,
            the page requested and browser information, to deliver the site and keep it
            secure. The legal basis is Art. 6(1)(f) GDPR (my legitimate interest in running
            the site securely). This data may be processed outside the EU, including in the
            USA.
          </p>
        </Section>

        <Section title="4. Sign-in and browser storage">
          <p>
            Sign-in uses Supabase Auth. When you sign in, your email address and password go
            to Supabase, and a session is stored in your browser's local storage so
            you stay signed in. Your choice of light or dark theme is also stored there.
            These entries are strictly necessary for the functions you use (§ 25(2) no. 2
            TDDDG). There are no tracking cookies and no analytics.
          </p>
        </Section>

        <Section title="5. My data and the services that process it">
          <p>Inside the app, the following services process my own data to provide its features:</p>
          <ul className="flex list-disc flex-col gap-1.5 pl-5">
            <li>
              <span className="font-medium">Supabase</span>: the database that stores my
              emails, invoices, transactions, chats and saved memories, and the sign-in
              service. With my transactions it keeps the expense category and labels I or the
              app give each one, and the trips I enter (name and dates).
            </li>
            <li>
              <span className="font-medium">Yahoo</span>: my mailbox, read over IMAP.
            </li>
            <li>
              <span className="font-medium">Enable Banking</span>: read-only access to my
              N26, ING and PayPal accounts, with my consent at the bank, for at most 180 days
              and revocable at any time. The app never sees bank logins.
            </li>
            <li>
              <span className="font-medium">OpenAI</span>: answers questions in the chats,
              receiving the earlier messages of that chat and your saved memories with each
              question, extracts payment data from invoices and news items from newsletters, writes
              plain explanations of news stories from the newsletters, marks security
              stories from their titles and blurbs, and creates search embeddings. Questions
              in the news chat may also go to OpenAI's web search, to look up details the
              newsletters lack. On the Phone page, your voice is sent from your browser
              straight to OpenAI's Realtime service during a call, which answers out loud and
              writes out what the persona says. That transcript is shown only on your screen;
              Borbfolio stores neither the audio nor the transcript. When you dictate in a
              chat, the recording passes through Borbfolio's server to OpenAI's transcription
              service and is not kept by Borbfolio. In conversation mode, your voice goes from
              your browser to OpenAI's Realtime service, which transcribes it and reads the
              chat's answers aloud. To sort my bank and PayPal expenses into
              categories, each expense no rule or earlier correction covers goes to OpenAI with
              its counterparty, payment text, amount, currency, date, bank and account name; never the
              IBAN.
            </li>
            <li>
              <span className="font-medium">TypeSafe</span>: sorts incoming emails into
              labels and ranks search results.
            </li>
            <li>
              <span className="font-medium">Telegram</span>: sends me notifications about new
              invoices (payee, amount, due date), big AI news headlines with short explanations, and
              alerts about AI security news with a short explanation.
            </li>
            <li>
              <span className="font-medium">Langfuse</span> (EU): technical traces of the
              assistants, without content: model names, tools used, token counts, timings and
              errors only.
            </li>
          </ul>
          <p>
            Some of these providers are based in the USA, so data may be processed there.
            The data is never sold, never shared for any other purpose, and never used for
            advertising.
          </p>
        </Section>

        <Section title="6. Your rights">
          <p>
            Under the GDPR you have the right to access, rectification, erasure, restriction
            of processing, data portability and objection. If an email you sent me is stored
            here and you want it removed, write to <Mail />. You can also complain to a data
            protection supervisory authority, for example the Berlin Commissioner for Data
            Protection and Freedom of Information.
          </p>
        </Section>

        <Section title="7. Contact">
          <p>
            For any question about privacy: <Mail />
          </p>
        </Section>

        <LegalLinks className="pt-4" />
      </main>
    </div>
  )
}
