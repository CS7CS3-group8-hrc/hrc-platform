import { useEffect, useRef, useState, type FormEvent } from 'react'
import { sendPing } from '../../api'

// Floating chat button on every signed-in page. Questions go frontend → central /api/ping → Kafka
// → explanation-service, which finds the matching policies (RAG) and asks the LLM to answer.
// There is no chat API yet, so it reuses the ping contract.
const ASSISTANT = 'explanation-service'

// explanation-service is regional; central's ping contract still needs a hospital id
const HOSPITAL_ID = 'H001'

type ChatMessage = {
  id: number
  from: 'user' | 'bot'
  text: string
  failed?: boolean
}

function ChatWidget() {
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const nextId = useRef(1)
  const bottom = useRef<HTMLDivElement>(null)

  // Keep the newest message in view
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending, open])

  function add(message: Omit<ChatMessage, 'id'>) {
    const id = nextId.current++
    setMessages(current => [...current, { ...message, id }])
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = input.trim()
    if (!text || sending) return

    add({ from: 'user', text })
    setInput('')
    setSending(true)
    try {
      const reply = await sendPing({ target: ASSISTANT, hospitalId: HOSPITAL_ID, text })
      add({ from: 'bot', text: reply.message ?? 'No answer.', failed: reply.status !== 'PingSaved' })
    } catch {
      add({ from: 'bot', text: 'Sorry, the assistant is not available right now.', failed: true })
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="fixed right-6 bottom-6 z-50 flex flex-col items-end gap-3">
      {open && (
        <section
          aria-label="Assistant"
          className="flex h-[28rem] w-80 flex-col overflow-hidden rounded-xl border border-border bg-surface shadow-lg sm:w-96"
        >
          <header className="flex items-center justify-between bg-primary px-4 py-3 text-white">
            <h2 className="text-sm font-semibold">Assistant</h2>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close assistant"
              className="rounded px-1 text-lg leading-none hover:opacity-80"
            >
              ×
            </button>
          </header>

          <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite">
            {messages.length === 0 && (
              <p className="text-center text-sm text-heading/50">Hi! Ask me about hospital policies.</p>
            )}

            {messages.map(m => (
              <div key={m.id} className={`flex ${m.from === 'user' ? 'justify-end' : 'justify-start'}`}>
                <p
                  className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-2 text-sm ${
                    m.from === 'user'
                      ? 'bg-primary text-white'
                      : m.failed
                        ? 'border border-red-200 bg-red-50 text-red-700'
                        : 'bg-page text-heading'
                  }`}
                >
                  {m.text}
                </p>
              </div>
            ))}

            {sending && (
              <p role="status" className="text-sm text-heading/50">
                Thinking...
              </p>
            )}
            <div ref={bottom} />
          </div>

          <form onSubmit={handleSubmit} className="flex gap-2 border-t border-border p-3">
            <input
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              disabled={sending}
              maxLength={500}
              placeholder="Type a message..."
              aria-label="Your message"
              className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-heading disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
            >
              Send
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        aria-label={open ? 'Close assistant' : 'Open assistant'}
        aria-expanded={open}
        className="flex h-14 w-14 items-center justify-center rounded-full bg-primary text-white shadow-lg transition hover:opacity-90"
      >
        {open ? (
          <span className="text-2xl leading-none">×</span>
        ) : (
          // Chat bubble icon
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className="h-6 w-6" aria-hidden="true">
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M8 10h8M8 14h5m-9 6 2.5-3H18a3 3 0 0 0 3-3V7a3 3 0 0 0-3-3H6a3 3 0 0 0-3 3v7a3 3 0 0 0 1 2.2V20Z"
            />
          </svg>
        )}
      </button>
    </div>
  )
}

export default ChatWidget
