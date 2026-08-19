import { useEffect, useState } from 'react'
import {
  getCurrentUser,
  isAuthenticated,
  logout,
} from './api/auth'
import { getMyMemberships } from './api/memberships'

import AppLayout from './layouts/AppLayout'
import DashboardPage from './components/DashboardPage'

import KnowledgeBasesPage from './pages/KnowledgeBasesPage'
import DocumentsPage from './pages/DocumentsPage'
import ChatPage from './pages/ChatPage'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'

import type { User } from './types/auth'
import type { Membership } from './types/membership'
import type { AppPage } from './types/app'

type AuthPage = 'login' | 'register'

function App() {
  const [user, setUser] = useState<User | null>(null)

  const [memberships, setMemberships] = useState<
    Membership[]
  >([])

  const [authPage, setAuthPage] =
    useState<AuthPage>('login')

  const [currentPage, setCurrentPage] =
    useState<AppPage>('dashboard')

  const [checkingAuth, setCheckingAuth] =
    useState(true)

  const [authError, setAuthError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function restoreSession() {
      if (!isAuthenticated()) {
        if (!cancelled) {
          setCheckingAuth(false)
        }

        return
      }

      setAuthError('')

      try {
        const currentUser = await getCurrentUser()

        if (cancelled) {
          return
        }

        setUser(currentUser)

        try {
          const userMemberships =
            await getMyMemberships()

          if (!cancelled) {
            setMemberships(userMemberships)
          }
        } catch (error) {
          if (!cancelled) {
            setMemberships([])

            setAuthError(
              error instanceof Error
                ? error.message
                : 'Unable to load tenant memberships',
            )
          }
        }
      } catch (error) {
        if (!cancelled) {
          logout()
          setUser(null)
          setMemberships([])

          setAuthError(
            error instanceof Error
              ? error.message
              : 'Unable to restore your session',
          )
        }
      } finally {
        if (!cancelled) {
          setCheckingAuth(false)
        }
      }
    }

    void restoreSession()

    return () => {
      cancelled = true
    }
  }, [])

  async function handleAuthenticated() {
    setAuthError('')
    setCheckingAuth(true)

    try {
      const currentUser = await getCurrentUser()

      setUser(currentUser)

      try {
        const userMemberships =
          await getMyMemberships()

        setMemberships(userMemberships)
      } catch (error) {
        setMemberships([])

        setAuthError(
          error instanceof Error
            ? error.message
            : 'Unable to load tenant memberships',
        )
      }
    } catch (error) {
      logout()
      setUser(null)
      setMemberships([])

      setAuthError(
        error instanceof Error
          ? error.message
          : 'Unable to load your account',
      )
    } finally {
      setCheckingAuth(false)
    }
  }

  function handleLogout() {
    logout()

    setUser(null)
    setMemberships([])
    setAuthError('')

    setAuthPage('login')
    setCurrentPage('dashboard')
  }

  if (checkingAuth) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="text-sm text-slate-500">
            Loading KnowledgeHub...
          </div>

          {authError && (
            <div className="mt-3 text-sm text-red-600">
              {authError}
            </div>
          )}
        </div>
      </div>
    )
  }

  if (!user) {
    if (authPage === 'register') {
      return (
        <RegisterPage
          onAuthenticated={() =>
            void handleAuthenticated()
          }
          onLogin={() => setAuthPage('login')}
        />
      )
    }

    return (
      <LoginPage
        onAuthenticated={() =>
          void handleAuthenticated()
        }
        onRegister={() =>
          setAuthPage('register')
        }
      />
    )
  }

  /*
   * From this point onward, `user` is guaranteed to be
   * a User because the `!user` branch above already returned.
   *
   * Keeping this as a separate constant also gives TypeScript
   * an explicit non-null User type.
   */
  const authenticatedUser: User = user

  const currentMembership =
    memberships[0] ?? null

  const tenantId =
    currentMembership?.tenant_id ?? null

  function renderPage() {
    if (!tenantId) {
      return (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800">
          {authError ||
            'No tenant membership is available for this account.'}
        </div>
      )
    }

    if (currentPage === 'knowledge-bases') {
      return (
        <KnowledgeBasesPage
          tenantId={tenantId}
        />
      )
    }

    if (currentPage === 'documents') {
      return (
        <DocumentsPage
          tenantId={tenantId}
          user={authenticatedUser}
        />
      )
    }

    if (currentPage === 'chat') {
      return (
        <ChatPage
          tenantId={tenantId}
        />
      )
    }

    return <DashboardPage />
  }

  return (
    <AppLayout
      user={authenticatedUser}
      onLogout={handleLogout}
      currentPage={currentPage}
      onNavigate={setCurrentPage}
    >
      {renderPage()}
    </AppLayout>
  )
}

export default App