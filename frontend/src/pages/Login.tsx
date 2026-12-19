import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Briefcase } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../lib/auth'
import { Callout, Spinner } from '../components/ui'

export default function Login() {
  const { signIn, signUp } = useAuth()
  const { data: boot } = useQuery({ queryKey: ['bootstrap'], queryFn: api.bootstrap })
  const [mode, setMode] = useState<'in' | 'up'>('in')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (boot && !boot.has_users) setMode('up')
  }, [boot])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'up') await signUp(email, password)
      else await signIn(email, password)
      window.location.href = '/'
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-plane px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-2.5">
          <span className="grid h-10 w-10 place-items-center rounded-xl2 bg-brand-500 text-white">
            <Briefcase className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-lg font-bold leading-tight text-ink">Job Search Dashboard</h1>
            <p className="text-xs text-ink-muted">Resume-driven discovery and tracking</p>
          </div>
        </div>

        <form onSubmit={submit} className="card space-y-4 p-6">
          <h2 className="text-base font-semibold text-ink">
            {mode === 'up' ? 'Create your account' : 'Sign in'}
          </h2>
          {boot && !boot.has_users && (
            <Callout tone="info">
              This is a fresh install. The first account you create becomes the owner of this
              dashboard. Everything stays on your own machine.
            </Callout>
          )}
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" className="input" type="email" required autoComplete="email"
                   value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <input id="password" className="input" type="password" required minLength={8}
                   autoComplete={mode === 'up' ? 'new-password' : 'current-password'}
                   value={password} onChange={(e) => setPassword(e.target.value)} />
            {mode === 'up' && <p className="mt-1 text-xs text-ink-faint">At least 8 characters.</p>}
          </div>
          {error && <Callout tone="critical">{error}</Callout>}
          <button className="btn-primary w-full" type="submit" disabled={busy}>
            {busy && <Spinner />} {mode === 'up' ? 'Create account' : 'Sign in'}
          </button>
          <button type="button" className="w-full text-center text-sm text-ink-muted hover:text-ink"
                  onClick={() => { setMode(mode === 'up' ? 'in' : 'up'); setError('') }}>
            {mode === 'up' ? 'Already have an account? Sign in' : 'Need an account? Create one'}
          </button>
        </form>
      </div>
    </div>
  )
}
