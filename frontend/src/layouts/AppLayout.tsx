import type { ReactNode } from 'react'
import Sidebar from '../components/Sidebar'
import Header from '../components/Header'
import type { User } from '../types/auth'
import type { AppPage } from '../types/app'

interface AppLayoutProps {
  children: ReactNode
  user: User
  onLogout: () => void
  currentPage: AppPage
  onNavigate: (page: AppPage) => void
}

function AppLayout({
  children,
  user,
  onLogout,
  currentPage,
  onNavigate,
}: AppLayoutProps) {
  return (
    <div className="min-h-screen bg-slate-50">
      <Sidebar
        currentPage={currentPage}
        onNavigate={onNavigate}
      />

      <div className="lg:pl-64">
        <Header
          user={user}
          onLogout={onLogout}
        />

        <main className="min-h-[calc(100vh-4rem)] p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  )
}

export default AppLayout