export const NA = 'Not Available'

export function formatDate(value?: string | null): string {
  if (!value) return NA
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return NA
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function formatDateShort(value?: string | null): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })
}

export function relativeDays(days: number | null | undefined): string {
  if (days === null || days === undefined) return 'Date not stated'
  if (days === 0) return 'Posted today'
  if (days === 1) return 'Posted yesterday'
  if (days < 7) return `Posted ${days} days ago`
  if (days < 14) return 'Posted last week'
  if (days < 31) return `Posted ${Math.floor(days / 7)} weeks ago`
  return `Posted ${Math.floor(days / 30)} month${days >= 60 ? 's' : ''} ago`
}

export function formatSalary(
  min: number | null, max: number | null, currency: string, fallback: string,
): string {
  if (min == null && max == null) return fallback || NA
  const cur = currency === 'INR' || !currency ? '₹' : `${currency} `
  const fmt = (n: number) => {
    if (cur === '₹') {
      if (n >= 100000) return `${(n / 100000).toFixed(n % 100000 === 0 ? 0 : 1)}L`
      if (n >= 1000) return `${(n / 1000).toFixed(0)}K`
    }
    return n.toLocaleString('en-IN', { maximumFractionDigits: 0 })
  }
  if (min != null && max != null && min !== max) return `${cur}${fmt(min)} – ${cur}${fmt(max)}`
  return `${cur}${fmt((min ?? max) as number)}`
}

export function formatExperience(job: {
  experience_min: number | null; experience_max: number | null; experience_text: string
}): string {
  if (job.experience_text) return job.experience_text
  const { experience_min: lo, experience_max: hi } = job
  if (lo != null && hi != null) return `${lo}–${hi} years`
  if (lo != null) return `${lo}+ years`
  return NA
}

export const MATCH_BANDS = [
  { min: 90, label: 'Excellent Match', token: 'var(--ordinal-1)', text: '#ffffff' },
  { min: 75, label: 'Good Match', token: 'var(--ordinal-2)', text: '#ffffff' },
  { min: 60, label: 'Moderate Match', token: 'var(--ordinal-3)', text: '#ffffff' },
  { min: 0, label: 'Low Match', token: 'var(--ordinal-4)', text: '#0b0b0b' },
]

export function matchBand(score: number | null | undefined) {
  if (score == null) return { min: 0, label: 'Not scored', token: '#e7e7e7', text: '#666666' }
  return MATCH_BANDS.find((b) => score >= b.min) ?? MATCH_BANDS[MATCH_BANDS.length - 1]
}

export const STATUS_META: Record<string, { label: string; tone: string }> = {
  interested: { label: 'Interested', tone: 'neutral' },
  shortlisted: { label: 'Shortlisted', tone: 'info' },
  applied: { label: 'Applied', tone: 'info' },
  hr_contacted: { label: 'HR Contacted', tone: 'info' },
  referral_requested: { label: 'Referral Requested', tone: 'info' },
  assessment: { label: 'Assessment', tone: 'warning' },
  interview_scheduled: { label: 'Interview Scheduled', tone: 'good' },
  rejected: { label: 'Rejected', tone: 'critical' },
  offer_received: { label: 'Offer Received', tone: 'good' },
}

export const TONE_CLASS: Record<string, string> = {
  neutral: 'bg-plane text-ink-muted border-hair',
  info: 'bg-brand-50 text-brand-700 border-brand-100',
  good: 'bg-green-50 text-state-goodInk border-green-200',
  warning: 'bg-amber-50 text-amber-800 border-amber-200',
  critical: 'bg-red-50 text-state-critical border-red-200',
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
}

export function pluralize(n: number, one: string, many?: string): string {
  return n === 1 ? one : many ?? `${one}s`
}
