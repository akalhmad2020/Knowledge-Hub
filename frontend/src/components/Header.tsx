import type { User } from '../types/auth'

interface HeaderProps {
  user: User
  onLogout: () => void
}

function Header({
  user,
  onLogout,
}: HeaderProps) {
  const initial =
    user.email.charAt(0).toUpperCase() || 'U'

  return (
    <header className="sticky top-0 z-30 h-16 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="flex h-full items-center justify-between px-4 sm:px-6 lg:px-8">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">
            KnowledgeHub
          </h1>

          <p className="hidden text-xs text-slate-500 sm:block">
            Manage your knowledge and conversations
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden text-right sm:block">
            <div className="text-sm font-medium text-slate-900">
              {user.email}
            </div>

            <div className="text-xs text-slate-400">
              Account
            </div>
          </div>

          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-900 text-sm font-semibold text-white">
            {initial}
          </div>

          <button
            type="button"
            onClick={onLogout}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50 hover:text-slate-900"
          >
            Sign out
          </button>
        </div>
      </div>
    </header>
  )
}

export default Header
