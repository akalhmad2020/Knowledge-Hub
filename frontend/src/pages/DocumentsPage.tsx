import { useEffect, useState } from 'react'
import {
  getDocumentsByKnowledgeBase,
  uploadDocument,
  extractDocumentText,
} from '../api/documents'
import {
  createProcessingJob,
  getLatestProcessingJob,
  processJob,
  type DocumentProcessingJob,
} from '../api/documentProcessing'
import { getKnowledgeBases } from '../api/knowledgeBases'
import type { Document } from '../types/document'
import type { KnowledgeBase } from '../types/knowledgeBase'
import type { User } from '../types/auth'

interface DocumentsPageProps {
  tenantId: string
  user: User
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function statusLabel(status: string): string {
  switch (status) {
    case 'uploaded':
      return 'Uploaded'

    case 'processing':
      return 'Processing'

    case 'ready':
      return 'Ready'

    case 'failed':
      return 'Failed'

    default:
      return status
  }
}

function statusClass(status: string): string {
  switch (status) {
    case 'ready':
      return 'bg-emerald-50 text-emerald-700 border-emerald-200'

    case 'processing':
      return 'bg-blue-50 text-blue-700 border-blue-200'

    case 'failed':
      return 'bg-red-50 text-red-700 border-red-200'

    default:
      return 'bg-slate-50 text-slate-600 border-slate-200'
  }
}

function DocumentsPage({
  tenantId,
  user,
}: DocumentsPageProps) {
  const [knowledgeBases, setKnowledgeBases] = useState<
    KnowledgeBase[]
  >([])

  const [selectedKnowledgeBaseId, setSelectedKnowledgeBaseId] =
    useState('')

  const [documents, setDocuments] = useState<Document[]>([])

  const [loadingKnowledgeBases, setLoadingKnowledgeBases] =
    useState(true)

  const [loadingDocuments, setLoadingDocuments] =
    useState(false)

  const [uploading, setUploading] = useState(false)

  const [processingId, setProcessingId] =
    useState<string | null>(null)

  const [jobByDocument, setJobByDocument] = useState<
    Record<string, DocumentProcessingJob | null>
  >({})

  const [extractingId, setExtractingId] =
    useState<string | null>(null)

  const [error, setError] = useState('')

  const [extractedText, setExtractedText] = useState<{
    filename: string
    text: string
  } | null>(null)

  /*
   * =========================================================
   * LOAD KNOWLEDGE BASES
   * =========================================================
   */

  useEffect(() => {
    let cancelled = false

    async function loadKnowledgeBases() {
      setLoadingKnowledgeBases(true)
      setError('')

      try {
        const data = await getKnowledgeBases(tenantId)

        if (cancelled) {
          return
        }

        setKnowledgeBases(data)

        if (data.length > 0) {
          setSelectedKnowledgeBaseId(data[0].id)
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

  /*
   * =========================================================
   * LOAD DOCUMENTS
   * =========================================================
   *
   * Important:
   * We intentionally do NOT call setDocuments([]) here.
   *
   * React's set-state-in-effect rule rejects synchronous
   * state updates inside effects.
   *
   * When there is no selected knowledge base, the UI simply
   * treats the document list as empty.
   */

  useEffect(() => {
    if (!selectedKnowledgeBaseId) {
      return
    }

    let cancelled = false

    async function loadDocuments() {
      setLoadingDocuments(true)
      setError('')

      try {
        const data = await getDocumentsByKnowledgeBase(
          tenantId,
          selectedKnowledgeBaseId,
        )

        if (!cancelled) {
          setDocuments(data)
        }
      } catch (error) {
        if (!cancelled) {
          setError(
            error instanceof Error
              ? error.message
              : 'Unable to load documents',
          )
        }
      } finally {
        if (!cancelled) {
          setLoadingDocuments(false)
        }
      }
    }

    void loadDocuments()

    return () => {
      cancelled = true
    }
  }, [tenantId, selectedKnowledgeBaseId])

  /*
   * =========================================================
   * UPLOAD
   * =========================================================
   */

  async function handleUpload(
    event: React.ChangeEvent<HTMLInputElement>,
  ) {
    const file = event.target.files?.[0]

    event.target.value = ''

    if (!file) {
      return
    }

    if (!selectedKnowledgeBaseId) {
      setError('Please select a knowledge base first')
      return
    }

    if (file.type !== 'application/pdf') {
      setError('Only PDF files are supported')
      return
    }

    setUploading(true)
    setError('')

    try {
      const document = await uploadDocument(
        tenantId,
        user.id,
        selectedKnowledgeBaseId,
        file,
      )

      setDocuments((current) => [
        document,
        ...current,
      ])
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to upload document',
      )
    } finally {
      setUploading(false)
    }
  }

  /*
   * =========================================================
   * START PROCESSING
   * =========================================================
   */

  async function handleStartProcessing(
    documentId: string,
  ) {
    setProcessingId(documentId)
    setError('')

    try {
      const job = await createProcessingJob(
        tenantId,
        documentId,
      )

      setJobByDocument((current) => ({
        ...current,
        [documentId]: job,
      }))

      setDocuments((current) =>
        current.map((document) =>
          document.id === documentId
            ? {
                ...document,
                status: 'processing',
              }
            : document,
        ),
      )
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to start document processing',
      )
    } finally {
      setProcessingId(null)
    }
  }

  /*
   * =========================================================
   * PROCESS JOB
   * =========================================================
   */

  async function handleProcessJob(
    documentId: string,
    jobId: string,
  ) {
    setProcessingId(documentId)
    setError('')

    try {
      const job = await processJob(
        tenantId,
        jobId,
      )

      setJobByDocument((current) => ({
        ...current,
        [documentId]: job,
      }))

      setDocuments((current) =>
        current.map((document) =>
          document.id === documentId
            ? {
                ...document,
                status:
                  job.status === 'completed' ||
                  job.status === 'ready'
                    ? 'ready'
                    : job.status === 'failed'
                      ? 'failed'
                      : 'processing',
                error_message:
                  job.error_message,
              }
            : document,
        ),
      )
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Document processing failed',
      )
    } finally {
      setProcessingId(null)
    }
  }

  /*
   * =========================================================
   * LOAD LATEST PROCESSING JOB
   * =========================================================
   */

  async function handleLoadLatestJob(
    documentId: string,
  ) {
    try {
      const job = await getLatestProcessingJob(
        tenantId,
        documentId,
      )

      setJobByDocument((current) => ({
        ...current,
        [documentId]: job,
      }))
    } catch {
      setJobByDocument((current) => ({
        ...current,
        [documentId]: null,
      }))
    }
  }

  /*
   * =========================================================
   * EXTRACT TEXT
   * =========================================================
   */

  async function handleExtractText(
    document: Document,
  ) {
    setExtractingId(document.id)
    setError('')

    try {
      const result = await extractDocumentText(
        tenantId,
        document.id,
      )

      setExtractedText({
        filename: document.filename,
        text: result.text,
      })
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : 'Unable to extract document text',
      )
    } finally {
      setExtractingId(null)
    }
  }

  /*
   * =========================================================
   * DERIVED DOCUMENTS
   * =========================================================
   *
   * Prevent displaying documents from the previously selected
   * knowledge base while a new knowledge base is being loaded.
   */

  const visibleDocuments = selectedKnowledgeBaseId
    ? documents
    : []

  return (
    <div className="mx-auto max-w-7xl">
      <div className="mb-8">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Documents
        </h2>

        <p className="mt-2 text-sm text-slate-500 sm:text-base">
          Upload, process, and inspect documents inside your
          knowledge bases.
        </p>
      </div>

      {error && (
        <div className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <section className="mb-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="w-full lg:max-w-xl">
            <label
              htmlFor="knowledge-base-select"
              className="mb-2 block text-sm font-medium text-slate-700"
            >
              Knowledge Base
            </label>

            {loadingKnowledgeBases ? (
              <div className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm text-slate-500">
                Loading knowledge bases...
              </div>
            ) : (
              <select
                id="knowledge-base-select"
                value={selectedKnowledgeBaseId}
                onChange={(event) => {
                  setSelectedKnowledgeBaseId(
                    event.target.value,
                  )
                  setJobByDocument({})
                  setExtractedText(null)
                }}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-slate-900 focus:ring-2 focus:ring-slate-200"
              >
                {knowledgeBases.length === 0 ? (
                  <option value="">
                    No knowledge bases available
                  </option>
                ) : (
                  knowledgeBases.map((knowledgeBase) => (
                    <option
                      key={knowledgeBase.id}
                      value={knowledgeBase.id}
                    >
                      {knowledgeBase.name}
                    </option>
                  ))
                )}
              </select>
            )}
          </div>

          <label
            className={`inline-flex cursor-pointer items-center justify-center rounded-lg px-5 py-2.5 text-sm font-semibold text-white transition ${
              uploading || !selectedKnowledgeBaseId
                ? 'cursor-not-allowed bg-slate-400'
                : 'bg-slate-900 hover:bg-slate-700'
            }`}
          >
            {uploading ? 'Uploading...' : 'Upload PDF'}

            <input
              type="file"
              accept="application/pdf,.pdf"
              className="hidden"
              disabled={
                uploading || !selectedKnowledgeBaseId
              }
              onChange={(event) =>
                void handleUpload(event)
              }
            />
          </label>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-100 px-6 py-5">
          <h3 className="font-semibold text-slate-900">
            Documents
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {visibleDocuments.length} document
            {visibleDocuments.length === 1 ? '' : 's'}.
          </p>
        </div>

        {loadingDocuments ? (
          <div className="px-6 py-12 text-center text-sm text-slate-500">
            Loading documents...
          </div>
        ) : visibleDocuments.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="text-4xl">▤</div>

            <h4 className="mt-4 font-medium text-slate-900">
              No documents yet
            </h4>

            <p className="mt-1 text-sm text-slate-500">
              Upload a PDF to start building your knowledge
              base.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {visibleDocuments.map((document) => {
              const job =
                jobByDocument[document.id] ?? null

              const busy =
                processingId === document.id

              return (
                <div
                  key={document.id}
                  className="p-6"
                  onMouseEnter={() => {
                    if (
                      !jobByDocument[document.id]
                    ) {
                      void handleLoadLatestJob(
                        document.id,
                      )
                    }
                  }}
                >
                  <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-3">
                        <h4 className="truncate font-semibold text-slate-900">
                          {document.filename}
                        </h4>

                        <span
                          className={`rounded-full border px-2.5 py-1 text-xs font-medium ${statusClass(
                            document.status,
                          )}`}
                        >
                          {statusLabel(
                            document.status,
                          )}
                        </span>
                      </div>

                      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
                        <span>
                          {formatFileSize(
                            document.file_size,
                          )}
                        </span>

                        <span>
                          {document.content_type}
                        </span>

                        <span>
                          ID: {document.id}
                        </span>
                      </div>

                      {document.error_message && (
                        <div className="mt-3 rounded-lg border border-red-100 bg-red-50 px-3 py-2 text-sm text-red-700">
                          {document.error_message}
                        </div>
                      )}

                      {job && (
                        <div className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
                          Processing job:{' '}

                          <span className="font-medium text-slate-700">
                            {job.status}
                          </span>

                          {' · '}

                          Attempts: {job.attempts}
                        </div>
                      )}
                    </div>

                    <div className="flex shrink-0 flex-wrap gap-2">
                      {(document.status ===
                        'uploaded' ||
                        document.status ===
                          'failed') && (
                        <button
                          type="button"
                          onClick={() =>
                            void handleStartProcessing(
                              document.id,
                            )
                          }
                          disabled={busy}
                          className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
                        >
                          {busy
                            ? 'Starting...'
                            : document.status ===
                                'failed'
                              ? 'Retry processing'
                              : 'Process'}
                        </button>
                      )}

                      {job &&
                        job.status !==
                          'completed' &&
                        job.status !== 'ready' &&
                        job.status !==
                          'failed' && (
                          <button
                            type="button"
                            onClick={() =>
                              void handleProcessJob(
                                document.id,
                                job.id,
                              )
                            }
                            disabled={busy}
                            className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60"
                          >
                            {busy
                              ? 'Processing...'
                              : 'Run now'}
                          </button>
                        )}

                      <button
                        type="button"
                        onClick={() =>
                          void handleExtractText(
                            document,
                          )
                        }
                        disabled={
                          extractingId ===
                          document.id
                        }
                        className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60"
                      >
                        {extractingId ===
                        document.id
                          ? 'Extracting...'
                          : 'Extract text'}
                      </button>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {extractedText && (
        <section className="mt-6 rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
            <div>
              <h3 className="font-semibold text-slate-900">
                Extracted text
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                {extractedText.filename}
              </p>
            </div>

            <button
              type="button"
              onClick={() =>
                setExtractedText(null)
              }
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
            >
              Close
            </button>
          </div>

          <pre className="max-h-[500px] overflow-auto whitespace-pre-wrap p-6 text-sm leading-6 text-slate-700">
            {extractedText.text}
          </pre>
        </section>
      )}
    </div>
  )
}

export default DocumentsPage