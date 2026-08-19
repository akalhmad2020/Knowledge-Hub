import type { AppPage } from '../types/app'

interface SidebarProps {
  currentPage: AppPage
  onNavigate: (page: AppPage) => void
}

function Sidebar({
  currentPage,
  onNavigate,
}: SidebarProps) {
  const items: {
    id: AppPage
    label: string
    icon: string
  }[] = [
    {
      id: 'dashboard',
      label: 'Dashboard',
      icon: '⌂',
    },
    {
      id: 'knowledge-bases',
      label: 'Knowledge Bases',
      icon: '▣',
    },
    {
      id: 'documents',
      label: 'Documents',
      icon: '▤',
    },
    {
      id: 'chat',
      label: 'AI Chat',
      icon: '✦',
    },
  ]

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-slate-200 bg-white lg:block">
      <div className="flex h-16 items-center border-b border-slate-200 px-6">
        <div>
          <div className="text-lg font-bold tracking-tight text-slate-900">
            KnowledgeHub
          </div>

          <div className="text-xs text-slate-400">
            AI Knowledge Platform
          </div>
        </div>
      </div>

      <nav className="p-4">
        <div className="mb-3 px-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Workspace
        </div>

        <div className="space-y-1">
          {items.map((item) => {
            const active = currentPage === item.id

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition ${
                  active
                    ? 'bg-slate-900 text-white'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <span className="w-5 text-center">
                  {item.icon}
                </span>

                {item.label}
              </button>
            )
          })}
        </div>
      </nav>
    </aside>
  )
}

export default Sidebar