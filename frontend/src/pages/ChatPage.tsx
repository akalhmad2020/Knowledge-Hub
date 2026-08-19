
import { useEffect, useState } from 'react'
import {
  createConversation,
  getConversation,
  getConversations,
  sendMessage,
} from '../api/chat'
import { getKnowledgeBases } from '../api/knowledgeBases'
import type {
  ChatAnswer,
  ChatMessage,
  Conversation,
} from '../types/chat'
import type { KnowledgeBase } from '../types/knowledgeBase'

interface ChatPageProps {
  tenantId: string
}

function ChatPage({ tenantId }: ChatPageProps) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selectedConversationId, setSelectedConversationId] =
    useState<string | null>(null)

  const [knowledgeBases, setKnowledgeBases] = useState<KnowledgeBase[]>([])
  const [selectedKnowledgeBaseId, setSelectedKnowledgeBaseId] =
    useState('')

  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [lastAnswer, setLastAnswer] = useState<ChatAnswer | null>(null)

  const [loadingConversations, setLoadingConversations] = useState(true)
  const [loadingKnowledgeBases, setLoadingKnowledgeBases] = useState(true)
  const [loadingMessages, setLoadingMessages] = useState(false)

  const [sending, setSending] = useState(false)
  const [creating, setCreating] = useState(false)
  const [showCreateForm, setShowCreateForm] = useState(false)

  const [message, setMessage] = useState('')
  const [newConversationTitle, setNewConversationTitle] =
    useState('New conversation')

  const [error, setError] = useState('')

  // =========================================================
  // LOAD KNOWLEDGE BASES
  // =========================================================

  useEffect(() => {
    let cancelled = false

    async function loadKnowledgeBases() {
      setLoadingKnowledgeBases(true)
      setError('')

      try {
        const result = await getKnowledgeBases(tenantId)

        if (cancelled) {
          return
        }

        setKnowledgeBases(result)

        if (result.length > 0) {
          setSelectedKnowledgeBaseId((current) => {
            if (
              current &&
              result.some(
                (knowledgeBase) =>
                  knowledgeBase.id === current,
              )
            ) {
              return current
            }

            return result[0].id
          })
        } else {
          setSelectedKnowledgeBaseId('')
        }
      } catch (error) {
        if (!cancelled) {
          setError(
            error instanceof Error
              ? error.message
              : 'Unable to load knowledge bases',
          )
        }
      } finally {
        if (!cancelled) {
          setLoadingKnowledgeBases(false)
        }
      }
    }

    void loadKnowledgeBases()

    return () => {
      cancelled = true
    }
  }, [tenantId])

  // =========================================================
  // LOAD CONVERSATIONS
  // =========================================================

  useEffect(() => {
    let cancelled = false

    async function loadConversations() {
      setLoadingConversations(true)
      setError('')

      try {
        const result = await getConversations(tenantId)

        if (cancelled) {
          return
        }

        setConversations(result)

        setSelectedConversationId((current) => {
          if (
            current &&
            result.some(
              (conversation) =>
                conversation.id === current,
            )
          ) {
            return current
          }

          return result.length > 0
            ? result[0].id
            : null
        })
      } catch (error) {
        if (!cancelled) {
          setError(
            error instanceof Error
              ? error.message
              : 'Unable to load conversations',
          )
        }
      } finally {
        if (!cancelled) {
          setLoadingConversations(false)
        }
      }
    }

    void loadConversations()

    return () => {
      cancelled = true
    }
  }, [tenantId])

  // =========================================================
  // LOAD SELECTED CONVERSATION
  // =========================================================

  useEffect(() => {
    if (!selectedConversationId) {
      return
    }

    const conversationId = selectedConversationId
    let cancelled = false

    async function loadConversation() {
      setLoadingMessages(true)
      setError('')
      setLastAnswer(null)

      try {
        const result = await getConversation(
          tenantId,
          conversationId,
        )

        if (!cancelled) {
          setMessages(result.messages)
        }
      } catch (error) {
        if (!cancelled) {
          setMessages([])

          setError(
            error instanceof Error
              ? error.message
              : 'Unable to load conversation',
          )
        }
      } finally {
        if (!cancelled) {
          setLoadingMessages(false)
        }
      }
    }

    void loadConversation()

    return () => {
      cancelled = true
    }
  }, [tenantId, selectedConversationId])

  // =========================================================
  // OPEN CREATE FORM
  // =========================================================

  function handleOpenCreateConversation() {
    setError('')

    if (knowledgeBases.length === 0) {
      setError(
        'Create a knowledge base before starting a conversation.',
      )
      return
    }

    if (!selectedKnowledgeBaseId) {
      setSelectedKnowledgeBaseId(knowledgeBases[0].id)
    }

    setNewConversationTitle('New conversation')
    setShowCreateForm(true)
  }

  // =========================================================
  // CREATE CONVERSATION
  // =========================================================

  async function handleCreateConversation() {
    if (!selectedKnowledgeBaseId) {
      setError(
        'Please select a knowledge base first.',
      )
      return
    }

    const title =
      newConversationTitle.trim() ||
      'New conversation'

    setCreating(true)
    setError('')

    try {
      const conversation = await createConversation(
        tenantId,
        {
          knowledge_base_id:
            selectedKnowledgeBaseId,
          title,
        },
      )

      setConversations((current) => [
        conversation,
        ...current,
      ])

      setSelectedConversationId(conversation.id)
      setMessages([])
      setLastAnswer(null)
      setShowCreateForm(false)
      setNewConversationTitle('New conversation')
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to create conversation',
      )
    } finally {
      setCreating(false)
    }
  }

  // =========================================================
  // SEND MESSAGE
  // =========================================================

  async function handleSendMessage() {
    const content = message.trim()

    if (!content) {
      return
    }

    if (!selectedConversationId) {
      setError(
        'Please select or create a conversation first.',
      )
      return
    }

    const conversationId = selectedConversationId

    setSending(true)
    setError('')

    try {
      const result = await sendMessage(
        tenantId,
        conversationId,
        content,
      )

      setMessages((current) => [
        ...current,
        result.user_message,
        result.assistant_message,
      ])

      setLastAnswer(result)
      setMessage('')

      setConversations((current) =>
        current.map((conversation) =>
          conversation.id === conversationId
            ? {
                ...conversation,
                updated_at:
                  result.assistant_message.created_at,
              }
            : conversation,
        ),
      )
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Failed to send message',
      )
    } finally {
      setSending(false)
    }
  }

  // =========================================================
  // KEYBOARD
  // =========================================================

  function handleMessageKeyDown(
    event: React.KeyboardEvent<HTMLTextAreaElement>,
  ) {
    if (
      event.key === 'Enter' &&
      !event.shiftKey
    ) {
      event.preventDefault()

      if (!sending) {
        void handleSendMessage()
      }
    }
  }

  const selectedConversation =
    selectedConversationId
      ? conversations.find(
          (conversation) =>
            conversation.id ===
            selectedConversationId,
        )
      : undefined

  const selectedKnowledgeBase =
    selectedKnowledgeBaseId
      ? knowledgeBases.find(
          (knowledgeBase) =>
            knowledgeBase.id ===
            selectedKnowledgeBaseId,
        )
      : undefined

  // =========================================================
  // RENDER
  // =========================================================

  return (
    <div className="mx-auto flex h-[calc(100vh-8rem)] max-w-7xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:flex-row">
      {/* =====================================================
          CONVERSATIONS SIDEBAR
          ===================================================== */}

      <aside className="flex w-full shrink-0 flex-col border-b border-slate-200 bg-slate-50 lg:w-80 lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between border-b border-slate-200 p-4">
          <div>
            <h2 className="font-semibold text-slate-900">
              Conversations
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Your KnowledgeHub chats
            </p>
          </div>

          <button
            type="button"
            onClick={
              handleOpenCreateConversation
            }
            disabled={
              creating ||
              loadingKnowledgeBases
            }
            className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {creating
              ? 'Creating...'
              : '+ New'}
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto">
          {loadingConversations ? (
            <div className="p-6 text-center text-sm text-slate-500">
              Loading conversations...
            </div>
          ) : conversations.length === 0 ? (
            <div className="p-6 text-center">
              <div className="text-3xl">💬</div>

              <p className="mt-3 text-sm font-medium text-slate-700">
                No conversations yet
              </p>

              <p className="mt-1 text-xs text-slate-500">
                Create a conversation to start
                chatting.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {conversations.map(
                (conversation) => {
                  const selected =
                    conversation.id ===
                    selectedConversationId

                  return (
                    <button
                      key={conversation.id}
                      type="button"
                      onClick={() => {
                        setSelectedConversationId(
                          conversation.id,
                        )
                        setError('')
                      }}
                      className={`w-full px-4 py-4 text-left transition ${
                        selected
                          ? 'bg-white'
                          : 'hover:bg-white/70'
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <div
                          className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-sm ${
                            selected
                              ? 'bg-slate-900 text-white'
                              : 'bg-slate-200 text-slate-600'
                          }`}
                        >
                          💬
                        </div>

                        <div className="min-w-0 flex-1">
                          <p
                            className={`truncate text-sm font-medium ${
                              selected
                                ? 'text-slate-900'
                                : 'text-slate-700'
                            }`}
                          >
                            {
                              conversation.title
                            }
                          </p>

                          <p className="mt-1 text-xs text-slate-400">
                            {new Date(
                              conversation.updated_at,
                            ).toLocaleDateString()}
                          </p>
                        </div>
                      </div>
                    </button>
                  )
                },
              )}
            </div>
          )}
        </div>
      </aside>

      {/* =====================================================
          CHAT
          ===================================================== */}

      <section className="flex min-h-0 flex-1 flex-col">
        {/* Header */}

        <header className="border-b border-slate-200 px-5 py-4">
          {selectedConversationId ? (
            <>
              <h1 className="font-semibold text-slate-900">
                {selectedConversation?.title ??
                  'Conversation'}
              </h1>

              <p className="mt-1 text-xs text-slate-500">
                Ask questions about your
                knowledge base.
              </p>
            </>
          ) : (
            <>
              <h1 className="font-semibold text-slate-900">
                KnowledgeHub Chat
              </h1>

              <p className="mt-1 text-xs text-slate-500">
                Create a conversation to start.
              </p>
            </>
          )}
        </header>

        {/* Error */}

        {error && (
          <div className="mx-5 mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {/* Create Conversation */}

        {showCreateForm && (
          <div className="mx-5 mt-4 rounded-xl border border-slate-200 bg-slate-50 p-5">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h3 className="font-semibold text-slate-900">
                  New conversation
                </h3>

                <p className="mt-1 text-xs text-slate-500">
                  Choose the knowledge base this
                  conversation should use.
                </p>
              </div>

              <button
                type="button"
                onClick={() =>
                  setShowCreateForm(false)
                }
                disabled={creating}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-60"
              >
                Cancel
              </button>
            </div>

            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <div>
                <label
                  htmlFor="chat-knowledge-base"
                  className="mb-2 block text-sm font-medium text-slate-700"
                >
                  Knowledge Base
                </label>

                {loadingKnowledgeBases ? (
                  <div className="rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-500">
                    Loading knowledge bases...
                  </div>
                ) : knowledgeBases.length ===
                  0 ? (
                  <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">
                    No knowledge bases
                    available.
                  </div>
                ) : (
                  <select
                    id="chat-knowledge-base"
                    value={
                      selectedKnowledgeBaseId
                    }
                    onChange={(event) =>
                      setSelectedKnowledgeBaseId(
                        event.target.value,
                      )
                    }
                    disabled={creating}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200 disabled:bg-slate-100"
                  >
                    {knowledgeBases.map(
                      (knowledgeBase) => (
                        <option
                          key={knowledgeBase.id}
                          value={knowledgeBase.id}
                        >
                          {knowledgeBase.name}
                        </option>
                      ),
                    )}
                  </select>
                )}
              </div>

              <div>
                <label
                  htmlFor="conversation-title"
                  className="mb-2 block text-sm font-medium text-slate-700"
                >
                  Conversation title
                </label>

                <input
                  id="conversation-title"
                  type="text"
                  value={newConversationTitle}
                  onChange={(event) =>
                    setNewConversationTitle(
                      event.target.value,
                    )
                  }
                  disabled={creating}
                  maxLength={255}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200 disabled:bg-slate-100"
                  placeholder="New conversation"
                />
              </div>
            </div>

            {selectedKnowledgeBase && (
              <p className="mt-3 text-xs text-slate-500">
                Using:{' '}
                <span className="font-medium text-slate-700">
                  {selectedKnowledgeBase.name}
                </span>
              </p>
            )}

            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() =>
                  void handleCreateConversation()
                }
                disabled={
                  creating ||
                  !selectedKnowledgeBaseId ||
                  knowledgeBases.length === 0
                }
                className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {creating
                  ? 'Creating...'
                  : 'Create conversation'}
              </button>
            </div>
          </div>
        )}

        {/* Messages */}

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-6">
          {!selectedConversationId ? (
            <div className="flex h-full items-center justify-center">
              <div className="max-w-md text-center">
                <div className="text-5xl">✦</div>

                <h2 className="mt-4 text-lg font-semibold text-slate-900">
                  Start a KnowledgeHub
                  conversation
                </h2>

                <p className="mt-2 text-sm leading-6 text-slate-500">
                  Choose a knowledge base and
                  create a conversation to ask
                  questions about your documents.
                </p>

                <button
                  type="button"
                  onClick={
                    handleOpenCreateConversation
                  }
                  disabled={
                    loadingKnowledgeBases ||
                    knowledgeBases.length === 0
                  }
                  className="mt-5 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {knowledgeBases.length ===
                  0
                    ? 'No knowledge base'
                    : 'Create conversation'}
                </button>
              </div>
            </div>
          ) : loadingMessages ? (
            <div className="flex h-full items-center justify-center text-sm text-slate-500">
              Loading conversation...
            </div>
          ) : messages.length === 0 ? (
            <div className="flex h-full items-center justify-center">
              <div className="max-w-md text-center">
                <div className="text-5xl">✦</div>

                <h2 className="mt-4 text-lg font-semibold text-slate-900">
                  Ask your knowledge base
                </h2>

                <p className="mt-2 text-sm leading-6 text-slate-500">
                  Ask a question about the
                  documents in this knowledge
                  base. KnowledgeHub will retrieve
                  relevant evidence before
                  answering.
                </p>
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-4xl space-y-5">
              {messages.map((chatMessage) => {
                const isUser =
                  chatMessage.role ===
                  'user'

                return (
                  <div
                    key={chatMessage.id}
                    className={`flex ${
                      isUser
                        ? 'justify-end'
                        : 'justify-start'
                    }`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-6 ${
                        isUser
                          ? 'bg-slate-900 text-white'
                          : 'border border-slate-200 bg-slate-50 text-slate-800'
                      }`}
                    >
                      <div className="mb-1 text-xs font-semibold opacity-60">
                        {isUser
                          ? 'You'
                          : 'KnowledgeHub'}
                      </div>

                      <div className="whitespace-pre-wrap">
                        {chatMessage.content}
                      </div>
                    </div>
                  </div>
                )
              })}

              {lastAnswer && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Latest answer
                  </p>

                  <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                    {
                      lastAnswer.assistant_message.content
                    }
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Composer */}

        <div className="border-t border-slate-200 bg-white p-4">
          <div className="mx-auto max-w-4xl">
            <div className="flex items-end gap-3">
              <textarea
                value={message}
                onChange={(event) =>
                  setMessage(event.target.value)
                }
                onKeyDown={
                  handleMessageKeyDown
                }
                disabled={
                  sending ||
                  !selectedConversationId
                }
                rows={3}
                placeholder={
                  selectedConversationId
                    ? 'Ask a question about your knowledge base...'
                    : 'Create a conversation first...'
                }
                className="min-h-[76px] flex-1 resize-none rounded-xl border border-slate-300 px-4 py-3 text-sm leading-6 outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200 disabled:cursor-not-allowed disabled:bg-slate-50"
              />

              <button
                type="button"
                onClick={() =>
                  void handleSendMessage()
                }
                disabled={
                  sending ||
                  !selectedConversationId ||
                  !message.trim()
                }
                className="rounded-xl bg-slate-900 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {sending
                  ? 'Sending...'
                  : 'Send'}
              </button>
            </div>

            <p className="mt-2 text-xs text-slate-400">
              Press Enter to send. Use
              Shift+Enter for a new line.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}

export default ChatPage

