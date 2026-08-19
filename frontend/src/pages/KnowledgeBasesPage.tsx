import { useEffect, useState } from 'react'
import {
  createKnowledgeBase,
  deleteKnowledgeBase,
  getKnowledgeBases,
  updateKnowledgeBase,
} from '../api/knowledgeBases'
import type {
  KnowledgeBase,
  KnowledgeBaseCreate,
} from '../types/knowledgeBase'

interface KnowledgeBasesPageProps {
  tenantId: string
}

function KnowledgeBasesPage({
  tenantId,
}: KnowledgeBasesPageProps) {
  const [knowledgeBases, setKnowledgeBases] = useState<KnowledgeBase[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [creating, setCreating] = useState(false)

  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingName, setEditingName] = useState('')
  const [editingDescription, setEditingDescription] = useState('')
  const [savingId, setSavingId] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    async function load() {
      setLoading(true)
      setError('')

      try {
        const data = await getKnowledgeBases(tenantId)

        if (!cancelled) {
          setKnowledgeBases(data)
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
          setLoading(false)
        }
      }
    }

    void load()

    return () => {
      cancelled = true
    }
  }, [tenantId])

  async function handleCreate() {
    if (!name.trim()) {
      setError('Knowledge base name is required')
      return
    }

    setCreating(true)
    setError('')

    const data: KnowledgeBaseCreate = {
      name: name.trim(),
      ...(description.trim()
        ? { description: description.trim() }
        : {}),
    }

    try {
      const knowledgeBase = await createKnowledgeBase(
        tenantId,
        data,
      )

      setKnowledgeBases((current) => [
        ...current,
        knowledgeBase,
      ])

      setName('')
      setDescription('')
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to create knowledge base',
      )
    } finally {
      setCreating(false)
    }
  }

  function startEditing(knowledgeBase: KnowledgeBase) {
    setEditingId(knowledgeBase.id)
    setEditingName(knowledgeBase.name)
    setEditingDescription(knowledgeBase.description ?? '')
    setError('')
  }

  function cancelEditing() {
    setEditingId(null)
    setEditingName('')
    setEditingDescription('')
  }

  async function handleSave(knowledgeBaseId: string) {
    if (!editingName.trim()) {
      setError('Knowledge base name is required')
      return
    }

    setSavingId(knowledgeBaseId)
    setError('')

    const data = {
      name: editingName.trim(),
      ...(editingDescription.trim()
        ? { description: editingDescription.trim() }
        : {}),
    }

    try {
      const updated = await updateKnowledgeBase(
        tenantId,
        knowledgeBaseId,
        data,
      )

      setKnowledgeBases((current) =>
        current.map((knowledgeBase) =>
          knowledgeBase.id === knowledgeBaseId
            ? updated
            : knowledgeBase,
        ),
      )

      cancelEditing()
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to update knowledge base',
      )
    } finally {
      setSavingId(null)
    }
  }

  async function handleDelete(knowledgeBaseId: string) {
    const confirmed = window.confirm(
      'Are you sure you want to delete this knowledge base?',
    )

    if (!confirmed) {
      return
    }

    setDeletingId(knowledgeBaseId)
    setError('')

    try {
      await deleteKnowledgeBase(
        tenantId,
        knowledgeBaseId,
      )

      setKnowledgeBases((current) =>
        current.filter(
          (knowledgeBase) =>
            knowledgeBase.id !== knowledgeBaseId,
        ),
      )
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to delete knowledge base',
      )
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <div className="mx-auto max-w-7xl">
      <div className="mb-8">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Knowledge Bases
        </h2>

        <p className="mt-2 text-sm text-slate-500 sm:text-base">
          Create and manage the knowledge collections used by
          KnowledgeHub.
        </p>
      </div>

      {error && (
        <div className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section className="mb-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h3 className="font-semibold text-slate-900">
            Create knowledge base
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            Organize documents into a searchable collection.
          </p>
        </div>

        <div className="mt-5 grid gap-4 lg:grid-cols-3">
          <div>
            <label
              htmlFor="knowledge-base-name"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Name
            </label>

            <input
              id="knowledge-base-name"
              value={name}
              onChange={(event) =>
                setName(event.target.value)
              }
              placeholder="My Knowledge Base"
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            />
          </div>

          <div>
            <label
              htmlFor="knowledge-base-description"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Description
            </label>

            <input
              id="knowledge-base-description"
              value={description}
              onChange={(event) =>
                setDescription(event.target.value)
              }
              placeholder="Optional description"
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={() => void handleCreate()}
              disabled={creating}
              className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {creating
                ? 'Creating...'
                : 'Create knowledge base'}
            </button>
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-100 px-6 py-5">
          <h3 className="font-semibold text-slate-900">
            Your knowledge bases
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {knowledgeBases.length} knowledge base
            {knowledgeBases.length === 1 ? '' : 's'}.
          </p>
        </div>

        {loading ? (
          <div className="px-6 py-12 text-center text-sm text-slate-500">
            Loading knowledge bases...
          </div>
        ) : knowledgeBases.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="text-4xl">▣</div>

            <h4 className="mt-4 font-medium text-slate-900">
              No knowledge bases yet
            </h4>

            <p className="mt-1 text-sm text-slate-500">
              Create your first knowledge base above.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {knowledgeBases.map((knowledgeBase) => (
              <div
                key={knowledgeBase.id}
                className="p-6"
              >
                {editingId === knowledgeBase.id ? (
                  <div className="grid gap-4 lg:grid-cols-3">
                    <input
                      value={editingName}
                      onChange={(event) =>
                        setEditingName(event.target.value)
                      }
                      className="rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
                    />

                    <input
                      value={editingDescription}
                      onChange={(event) =>
                        setEditingDescription(
                          event.target.value,
                        )
                      }
                      className="rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
                    />

                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          void handleSave(knowledgeBase.id)
                        }
                        disabled={
                          savingId === knowledgeBase.id
                        }
                        className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60"
                      >
                        {savingId === knowledgeBase.id
                          ? 'Saving...'
                          : 'Save'}
                      </button>

                      <button
                        type="button"
                        onClick={cancelEditing}
                        className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                    <div className="min-w-0">
                      <h4 className="font-semibold text-slate-900">
                        {knowledgeBase.name}
                      </h4>

                      <p className="mt-1 text-sm text-slate-500">
                        {knowledgeBase.description ||
                          'No description'}
                      </p>

                      <p className="mt-2 truncate text-xs text-slate-400">
                        ID: {knowledgeBase.id}
                      </p>
                    </div>

                    <div className="flex shrink-0 gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          startEditing(knowledgeBase)
                        }
                        className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
                      >
                        Edit
                      </button>

                      <button
                        type="button"
                        onClick={() =>
                          void handleDelete(knowledgeBase.id)
                        }
                        disabled={
                          deletingId === knowledgeBase.id
                        }
                        className="rounded-lg border border-red-200 px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-60"
                      >
                        {deletingId === knowledgeBase.id
                          ? 'Deleting...'
                          : 'Delete'}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

export default KnowledgeBasesPage
