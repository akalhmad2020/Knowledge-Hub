
const stats = [
  {
    label: 'Knowledge Bases',
    value: '0',
    description: 'Knowledge collections',
  },
  {
    label: 'Documents',
    value: '0',
    description: 'Uploaded documents',
  },
  {
    label: 'Conversations',
    value: '0',
    description: 'AI conversations',
  },
]

function DashboardPage() {
  return (
    <div className="mx-auto max-w-7xl">
      <div className="mb-8">
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Welcome to KnowledgeHub
        </h2>

        <p className="mt-2 text-sm text-slate-500 sm:text-base">
          Build knowledge bases, process documents, and ask questions using
          AI-powered retrieval.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {stats.map((stat) => (
          <div
            key={stat.label}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div className="text-sm font-medium text-slate-500">
              {stat.label}
            </div>

            <div className="mt-3 text-3xl font-bold text-slate-900">
              {stat.value}
            </div>

            <div className="mt-1 text-xs text-slate-400">
              {stat.description}
            </div>
          </div>
        ))}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-slate-900">
                Knowledge Bases
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                Your knowledge collections will appear here.
              </p>
            </div>

            <button
              type="button"
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-700"
            >
              New Knowledge Base
            </button>
          </div>

          <div className="mt-8 rounded-lg border border-dashed border-slate-300 px-6 py-12 text-center">
            <div className="text-3xl">▣</div>

            <h4 className="mt-3 font-medium text-slate-900">
              No knowledge bases yet
            </h4>

            <p className="mt-1 text-sm text-slate-500">
              Create your first knowledge base to start uploading documents.
            </p>
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="font-semibold text-slate-900">
            Quick Start
          </h3>

          <div className="mt-5 space-y-4">
            <div className="flex gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                1
              </div>

              <div>
                <div className="text-sm font-medium text-slate-900">
                  Create a knowledge base
                </div>

                <div className="mt-1 text-xs text-slate-500">
                  Organize your documents.
                </div>
              </div>
            </div>

            <div className="flex gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                2
              </div>

              <div>
                <div className="text-sm font-medium text-slate-900">
                  Upload documents
                </div>

                <div className="mt-1 text-xs text-slate-500">
                  Process PDFs and other content.
                </div>
              </div>
            </div>

            <div className="flex gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                3
              </div>

              <div>
                <div className="text-sm font-medium text-slate-900">
                  Ask questions
                </div>

                <div className="mt-1 text-xs text-slate-500">
                  Use RAG-powered chat.
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}

export default DashboardPage