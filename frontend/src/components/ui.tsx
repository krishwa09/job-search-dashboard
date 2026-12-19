import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertCircle, CheckCircle2, Info, Loader2, X } from 'lucide-react'

export function Spinner({ className = 'h-4 w-4' }: { className?: string }) {
  return <Loader2 className={`${className} animate-spin`} aria-hidden />
}

export function PageHeader({
  title, subtitle, actions,
}: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl font-bold tracking-tight text-ink">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function EmptyState({
  icon, title, body, action,
}: { icon?: ReactNode; title: string; body?: ReactNode; action?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center justify-center px-6 py-14 text-center">
      {icon && <div className="mb-3 text-ink-faint">{icon}</div>}
      <h3 className="text-base font-semibold text-ink">{title}</h3>
      {body && <div className="mt-1.5 max-w-lg text-sm text-ink-muted">{body}</div>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function Callout({
  tone = 'info', title, children,
}: { tone?: 'info' | 'warning' | 'good' | 'critical'; title?: string; children: ReactNode }) {
  const map = {
    info: { cls: 'bg-brand-50 border-brand-100 text-brand-700', Icon: Info },
    warning: { cls: 'bg-amber-50 border-amber-200 text-amber-900', Icon: AlertCircle },
    good: { cls: 'bg-green-50 border-green-200 text-state-goodInk', Icon: CheckCircle2 },
    critical: { cls: 'bg-red-50 border-red-200 text-state-critical', Icon: AlertCircle },
  }[tone]
  const { Icon } = map
  return (
    <div className={`flex gap-3 rounded-xl2 border px-4 py-3 text-sm ${map.cls}`}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div className="min-w-0 leading-relaxed">
        {title && <div className="font-semibold">{title}</div>}
        <div className={title ? 'mt-0.5' : ''}>{children}</div>
      </div>
    </div>
  )
}

export function Modal({
  open, onClose, title, children, footer, wide,
}: {
  open: boolean; onClose: () => void; title: string
  children: ReactNode; footer?: ReactNode; wide?: boolean
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-4 sm:p-8">
      <div
        className={`card animate-fade-up my-auto w-full ${wide ? 'max-w-3xl' : 'max-w-lg'} shadow-pop`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="flex items-center justify-between border-b border-hair px-5 py-3.5">
          <h2 className="text-base font-semibold text-ink">{title}</h2>
          <button onClick={onClose} className="rounded-md p-1 text-ink-muted hover:bg-plane" aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-hair px-5 py-3.5">{footer}</div>}
      </div>
    </div>
  )
}

export function Drawer({
  open, onClose, title, children,
}: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode }) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/40" onClick={onClose}>
      <aside
        className="animate-slide-in flex h-full w-full max-w-2xl flex-col bg-surface shadow-pop"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        <header className="flex items-start justify-between gap-4 border-b border-hair px-6 py-4">
          <div className="min-w-0">{title}</div>
          <button onClick={onClose} className="rounded-md p-1.5 text-ink-muted hover:bg-plane" aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </header>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
      </aside>
    </div>
  )
}

/** Editable list of short strings (skills, roles, locations, keywords). */
export function TagInput({
  values, onChange, placeholder, suggestions = [],
}: {
  values: string[]; onChange: (next: string[]) => void
  placeholder?: string; suggestions?: string[]
}) {
  const [draft, setDraft] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)

  const add = (raw: string) => {
    const value = raw.trim().replace(/,$/, '')
    if (!value) return
    if (values.some((v) => v.toLowerCase() === value.toLowerCase())) { setDraft(''); return }
    onChange([...values, value])
    setDraft('')
  }
  const remove = (index: number) => onChange(values.filter((_, i) => i !== index))

  const open = draft.trim().length > 0
  const matches = open
    ? suggestions
        .filter((s) => s.toLowerCase().includes(draft.trim().toLowerCase()))
        .filter((s) => !values.some((v) => v.toLowerCase() === s.toLowerCase()))
        .slice(0, 6)
    : []

  return (
    <div className="relative">
      <div
        className="flex min-h-[42px] flex-wrap items-center gap-1.5 rounded-lg border border-hair bg-surface px-2 py-1.5 focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-500/20"
        onClick={() => inputRef.current?.focus()}
      >
        {values.map((value, index) => (
          <span key={`${value}-${index}`} className="chip bg-brand-50 border-brand-100 text-brand-700">
            {value}
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); remove(index) }}
              className="ml-0.5 rounded hover:text-brand-800"
              aria-label={`Remove ${value}`}
            >
              <X className="h-3 w-3" />
            </button>
          </span>
        ))}
        <input
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add(draft) }
            else if (e.key === 'Backspace' && !draft && values.length) remove(values.length - 1)
          }}
          onBlur={() => add(draft)}
          placeholder={values.length ? '' : placeholder}
          className="min-w-[110px] flex-1 bg-transparent px-1 py-0.5 text-sm outline-none placeholder:text-ink-faint"
        />
      </div>
      {matches.length > 0 && (
        <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-hair bg-surface shadow-pop">
          {matches.map((s) => (
            <button
              key={s}
              type="button"
              onMouseDown={(e) => { e.preventDefault(); add(s) }}
              className="block w-full px-3 py-1.5 text-left text-sm hover:bg-plane"
            >
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

export function Toggle({
  checked, onChange, label,
}: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex items-center gap-2.5 text-sm text-ink"
    >
      <span
        className={`relative inline-flex h-5 w-9 shrink-0 rounded-full transition-colors ${
          checked ? 'bg-brand-500' : 'bg-rule'
        }`}
      >
        <span
          className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform ${
            checked ? 'translate-x-[18px]' : 'translate-x-0.5'
          }`}
        />
      </span>
      {label}
    </button>
  )
}
