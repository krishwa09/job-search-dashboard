import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import {
  Briefcase, CheckCircle2, FileText, LayoutDashboard, LogOut, Search,
  Send, Settings as SettingsIcon, UserRound, Users,
} from 'lucide-react'
import { useAuth } from './lib/auth'
import { Spinner } from './components/ui'
import Dashboard from './pages/Dashboard'
import DiscoverJobs from './pages/DiscoverJobs'
import Shortlisted from './pages/Shortlisted'
import AppliedJobs from './pages/AppliedJobs'
import { HRRecruiters, LinkedInContacts } from './pages/ContactsPage'
import MyResume from './pages/MyResume'
import MyProfile from './pages/MyProfile'
import Settings from './pages/Settings'
import Login from './pages/Login'

const NAV = [
  { to: '/', label: 'Dashboard', Icon: LayoutDashboard, end: true },
  { to: '/discover', label: 'Discover Jobs', Icon: Search },
  { to: '/shortlisted', label: 'Shortlisted Jobs', Icon: CheckCircle2 },
  { to: '/applied', label: 'Applied Jobs', Icon: Send },
  { to: '/linkedin-contacts', label: 'LinkedIn Contacts', Icon: Users },
  { to: '/hr-recruiters', label: 'HR & Recruiters', Icon: UserRound },
  { to: '/resume', label: 'My Resume', Icon: FileText },
  { to: '/profile', label: 'My Profile', Icon: UserRound },
  { to: '/settings', label: 'Settings', Icon: SettingsIcon },
]

function Shell({ children }: { children: React.ReactNode }) {
  const { user, signOut } = useAuth()
  const location = useLocation()

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-hair bg-surface lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl2 bg-brand-500 text-white">
            <Briefcase className="h-4.5 w-4.5" />
          </span>
          <div className="min-w-0">
            <div className="truncate text-sm font-bold leading-tight text-ink">Job Search</div>
            <div className="truncate text-xs text-ink-muted">Dashboard</div>
          </div>
        </div>

        <nav className="flex-1 space-y-0.5 px-3">
          {NAV.map(({ to, label, Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-brand-50 text-brand-700'
                    : 'text-ink-muted hover:bg-plane hover:text-ink'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-hair px-3 py-3">
          <div className="truncate px-2 pb-2 text-xs text-ink-faint" title={user?.email}>
            {user?.email}
          </div>
          <button onClick={signOut}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium text-ink-muted hover:bg-plane hover:text-ink">
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      </aside>

      {/* Mobile nav */}
      <nav className="fixed bottom-0 left-0 right-0 z-30 flex overflow-x-auto border-t border-hair bg-surface px-2 py-1.5 lg:hidden">
        {NAV.map(({ to, label, Icon, end }) => (
          <NavLink key={to} to={to} end={end}
                   className={({ isActive }) =>
                     `flex min-w-[68px] flex-col items-center gap-0.5 rounded-lg px-2 py-1.5 text-[10px] font-medium ${
                       isActive ? 'text-brand-600' : 'text-ink-muted'
                     }`
                   }>
            <Icon className="h-4 w-4" />
            <span className="truncate">{label.split(' ')[0]}</span>
          </NavLink>
        ))}
      </nav>

      <main key={location.pathname} className="min-w-0 flex-1 animate-fade-up px-4 pb-24 pt-6 lg:px-8 lg:pb-10">
        <div className="mx-auto max-w-[1400px]">{children}</div>
      </main>
    </div>
  )
}

export default function App() {
  const { user, loading } = useAuth()

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center gap-2 text-sm text-ink-muted">
        <Spinner /> Loading…
      </div>
    )
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }

  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/discover" element={<DiscoverJobs />} />
        <Route path="/shortlisted" element={<Shortlisted />} />
        <Route path="/applied" element={<AppliedJobs />} />
        <Route path="/linkedin-contacts" element={<LinkedInContacts />} />
        <Route path="/hr-recruiters" element={<HRRecruiters />} />
        <Route path="/resume" element={<MyResume />} />
        <Route path="/profile" element={<MyProfile />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/login" element={<Navigate to="/" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  )
}
