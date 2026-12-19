import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Building2, CalendarDays, CheckSquare, ExternalLink, IndianRupee,
  MapPin, Square, Sparkles, UserRound, Users,
} from 'lucide-react'
import type { Job } from '../api/types'
import { api } from '../api/client'
import {
  NA, formatDate, formatExperience, formatSalary, matchBand, relativeDays,
} from '../lib/format'
import { StatusSelect } from './StatusSelect'

export function MatchBadge({ score, category }: { score: number | null; category: string }) {
  const band = matchBand(score)
  if (score == null) {
    return <span className="chip">Not scored</span>
  }
  return (
    <span
      className="inline-flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-bold"
      style={{ background: band.token, color: band.text }}
      title={`${category}: ${score.toFixed(0)} out of 100`}
    >
      <span className="tabular">{score.toFixed(0)}%</span>
      <span className="font-semibold opacity-90">{(category || band.label).replace(' Match', '')}</span>
    </span>
  )
}

/** One job, carrying all five essential information sections. */
export function JobCard({ job, onOpen }: { job: Job; onOpen: (job: Job) => void }) {
  const qc = useQueryClient()
  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['jobs'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const markApplied = useMutation({
    mutationFn: (applied: boolean) => api.markApplied(job.id, applied),
    onSuccess: invalidate,
  })
  const setStatus = useMutation({
    mutationFn: (status: string) => api.setStatus(job.id, status),
    onSuccess: invalidate,
  })

  const isApplied = Boolean(job.application?.applied_at)
  const applyLink = job.apply_url || job.url
  const expired = job.link_status === 'expired'

  return (
    <article className="card p-5 transition-shadow hover:shadow-pop">
      {/* A. JOB DETAILS */}
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => onOpen(job)}
              className="truncate text-left text-base font-bold text-ink hover:text-brand-600"
            >
              {job.title}
            </button>
            {job.is_new_today && (
              <span className="chip border-green-200 bg-green-50 text-state-goodInk">New today</span>
            )}
            {job.is_remote && <span className="chip">Remote</span>}
            {expired && (
              <span className="chip border-red-200 bg-red-50 text-state-critical">Link expired</span>
            )}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-muted">
            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
              <Building2 className="h-3.5 w-3.5 text-ink-faint" />
              {job.company || NA}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-ink-faint" />
              {job.location || NA}
            </span>
          </div>
        </div>
        <MatchBadge score={job.match_score} category={job.match_category} />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-ink-muted">
        <span className="inline-flex items-center gap-1.5">
          <IndianRupee className="h-3.5 w-3.5 text-ink-faint" />
          {formatSalary(job.salary_min, job.salary_max, job.salary_currency, job.salary_text)}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <Sparkles className="h-3.5 w-3.5 text-ink-faint" />
          {formatExperience(job)}
        </span>
        {/* B. DATE OF JOB OPENING */}
        <span className="inline-flex items-center gap-1.5">
          <CalendarDays className="h-3.5 w-3.5 text-ink-faint" />
          {relativeDays(job.days_since_posted)}
          {job.posted_at && <span className="text-ink-faint">· {formatDate(job.posted_at)}</span>}
        </span>
        {job.source_updated_at && (
          <span className="text-ink-faint">Updated {formatDate(job.source_updated_at)}</span>
        )}
        <span className="chip">{job.source_label || job.source}</span>
        {job.duplicate_sources.length > 0 && (
          <span className="chip" title={job.duplicate_sources.map((d) => d.label).join(', ')}>
            +{job.duplicate_sources.length} other {job.duplicate_sources.length === 1 ? 'portal' : 'portals'}
          </span>
        )}
      </div>

      {job.skills.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {job.skills.slice(0, 9).map((skill) => {
            const have = job.matched_skills.some((m) => m.toLowerCase() === skill.toLowerCase())
            return (
              <span
                key={skill}
                className={`chip ${have ? 'border-brand-100 bg-brand-50 text-brand-700' : ''}`}
                title={have ? 'On your resume' : 'Not on your resume'}
              >
                {skill}
              </span>
            )
          })}
          {job.skills.length > 9 && <span className="chip">+{job.skills.length - 9}</span>}
        </div>
      )}

      {job.description_summary && (
        <p className="mt-3 line-clamp-2 text-sm leading-relaxed text-ink-muted">
          {job.description_summary}
        </p>
      )}

      {/* C / D / E  — apply link, referral contacts, HR contacts */}
      <div className="mt-4 grid gap-2 border-t border-hair pt-4 sm:grid-cols-3">
        <a
          href={applyLink || undefined}
          target="_blank"
          rel="noreferrer"
          className={`flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs transition-colors ${
            applyLink ? 'bg-plane hover:bg-brand-50' : 'cursor-not-allowed bg-plane opacity-60'
          }`}
          onClick={(e) => { if (!applyLink) e.preventDefault() }}
        >
          <ExternalLink className="h-4 w-4 shrink-0 text-brand-500" />
          <span className="min-w-0">
            <span className="block font-semibold text-ink">Apply</span>
            <span className="block truncate text-ink-faint">
              {applyLink ? `on ${job.source_label || job.source}` : NA}
            </span>
          </span>
        </a>

        <button
          onClick={() => onOpen(job)}
          className="flex items-center gap-2 rounded-lg bg-plane px-2.5 py-2 text-left text-xs hover:bg-brand-50"
        >
          <Users className="h-4 w-4 shrink-0 text-brand-500" />
          <span className="min-w-0">
            <span className="block font-semibold text-ink">
              {job.referral_contacts.length || 0} referral {job.referral_contacts.length === 1 ? 'contact' : 'contacts'}
            </span>
            <span className="block truncate text-ink-faint">
              {job.referral_contacts.length
                ? job.referral_contacts.map((c) => c.full_name || NA).slice(0, 2).join(', ')
                : NA}
            </span>
          </span>
        </button>

        <button
          onClick={() => onOpen(job)}
          className="flex items-center gap-2 rounded-lg bg-plane px-2.5 py-2 text-left text-xs hover:bg-brand-50"
        >
          <UserRound className="h-4 w-4 shrink-0 text-brand-500" />
          <span className="min-w-0">
            <span className="block font-semibold text-ink">HR contact</span>
            <span className="block truncate text-ink-faint">
              {job.hr_contacts[0]?.email || job.hr_contacts[0]?.full_name || NA}
            </span>
          </span>
        </button>
      </div>

      {/* Application tracking */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={() => markApplied.mutate(!isApplied)}
          disabled={markApplied.isPending}
          className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-medium transition-colors ${
            isApplied
              ? 'border-green-200 bg-green-50 text-state-goodInk'
              : 'border-hair bg-surface text-ink hover:bg-plane'
          }`}
        >
          {isApplied ? <CheckSquare className="h-4 w-4" /> : <Square className="h-4 w-4" />}
          Mark as Applied
        </button>

        <div className="flex items-center gap-2">
          {job.application && (
            <StatusSelect
              value={job.application.status}
              onChange={(status) => setStatus.mutate(status)}
              disabled={setStatus.isPending}
            />
          )}
          <button onClick={() => onOpen(job)} className="btn-ghost">Details</button>
        </div>
      </div>
    </article>
  )
}
