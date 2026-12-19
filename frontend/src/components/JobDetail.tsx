import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  CalendarDays, ExternalLink, Info, Linkedin, Link2, Plus,
  RefreshCw, Search, Sparkles,
} from 'lucide-react'
import type { Contact, Job } from '../api/types'
import { api } from '../api/client'
import {
  NA, formatDate, formatExperience, formatSalary, relativeDays,
} from '../lib/format'
import { Callout, Drawer, Modal, Spinner } from './ui'
import { MatchBadge } from './JobCard'
import { ContactCard } from './ContactCard'
import { StatusSelect } from './StatusSelect'

const COMPONENT_LABELS: Record<string, string> = {
  skills: 'Technical skills',
  experience: 'Experience',
  role: 'Role compatibility',
  education: 'Education',
  location: 'Location',
  salary: 'Salary',
}

function AddContactModal({
  job, open, onClose,
}: { job: Job; open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const [form, setForm] = useState<{
    kind: 'referral' | 'hr'
    full_name: string; designation: string
    linkedin_url: string; email: string; phone: string
  }>({
    kind: 'referral', full_name: '', designation: '',
    linkedin_url: '', email: '', phone: '',
  })
  const create = useMutation({
    mutationFn: () => api.createContact({ ...form, job_id: job.id, company: job.company }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['job-contacts', job.id] })
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['contacts'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      setForm({ kind: 'referral', full_name: '', designation: '', linkedin_url: '', email: '', phone: '' })
      onClose()
    },
  })

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Add a contact at ${job.company}`}
      footer={
        <>
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button
            className="btn-primary"
            disabled={create.isPending || (!form.full_name && !form.linkedin_url && !form.email)}
            onClick={() => create.mutate()}
          >
            {create.isPending && <Spinner />} Save contact
          </button>
        </>
      }
    >
      <div className="space-y-3">
        <div>
          <label className="label">Contact type</label>
          <select
            className="input"
            value={form.kind}
            onChange={(e) => setForm({ ...form, kind: e.target.value as 'referral' | 'hr' })}
          >
            <option value="referral">Referral contact (employee)</option>
            <option value="hr">HR / recruiter</option>
          </select>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label">Full name</label>
            <input className="input" value={form.full_name}
                   onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div>
            <label className="label">Designation</label>
            <input className="input" placeholder="e.g. Senior SDET" value={form.designation}
                   onChange={(e) => setForm({ ...form, designation: e.target.value })} />
          </div>
        </div>
        <div>
          <label className="label">LinkedIn profile URL</label>
          <input className="input" placeholder="https://www.linkedin.com/in/…" value={form.linkedin_url}
                 onChange={(e) => setForm({ ...form, linkedin_url: e.target.value })} />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label">Email</label>
            <input className="input" type="email" value={form.email}
                   onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <label className="label">Phone</label>
            <input className="input" value={form.phone}
                   onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
        </div>
        {create.isError && (
          <Callout tone="critical">{(create.error as Error).message}</Callout>
        )}
        <p className="text-xs text-ink-faint">
          Only record details that are publicly available on a professional profile or a company
          careers page.
        </p>
      </div>
    </Modal>
  )
}

function ContactsSection({ job }: { job: Job }) {
  const qc = useQueryClient()
  const [addOpen, setAddOpen] = useState(false)

  const { data, isLoading } = useQuery({
    queryKey: ['job-contacts', job.id],
    queryFn: () => api.jobContacts(job.id),
  })

  const discover = useMutation({
    mutationFn: () => api.discoverContacts(job.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['job-contacts', job.id] })
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const remove = useMutation({
    mutationFn: (id: number) => api.deleteContact(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['job-contacts', job.id] })
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const referrals = data?.referral_contacts ?? []
  const hr = data?.hr_contacts ?? []
  const note = discover.data?.note || data?.lookup_note || ''
  const enrichmentOn = Object.values(data?.enrichment ?? {}).some(Boolean)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-ink">People to contact</h3>
        <div className="flex gap-2">
          <button className="btn-ghost" onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Add contact
          </button>
          <button
            className="btn-primary"
            onClick={() => discover.mutate()}
            disabled={discover.isPending}
          >
            {discover.isPending ? <Spinner /> : <Search className="h-4 w-4" />}
            Look up contacts
          </button>
        </div>
      </div>

      {note && (
        <Callout tone={enrichmentOn ? 'warning' : 'info'} title="Nothing was invented here">
          {note}
        </Callout>
      )}

      {isLoading ? (
        <div className="flex items-center gap-2 text-sm text-ink-muted"><Spinner /> Loading contacts…</div>
      ) : (
        <>
          {/* D. LINKEDIN PEOPLE TO CONTACT */}
          <div>
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
              <Linkedin className="h-3.5 w-3.5" /> LinkedIn people to contact for a referral
            </div>
            {referrals.length ? (
              <div className="space-y-2">
                {referrals.map((c: Contact) => (
                  <ContactCard key={c.id} contact={c} onDelete={(id) => remove.mutate(id)} />
                ))}
              </div>
            ) : (
              <p className="rounded-lg bg-plane px-3 py-2.5 text-sm text-ink-muted">
                <span className="font-semibold text-ink">{NA}</span> — no referral contacts have been
                found or saved for this job yet.
              </p>
            )}

            {(data?.linkedin_search_links ?? []).length > 0 && (
              <div className="mt-3 rounded-xl2 border border-hair bg-plane p-3">
                <p className="mb-2 text-xs font-semibold text-ink">Find them on LinkedIn yourself</p>
                <div className="space-y-1.5">
                  {data!.linkedin_search_links.map((link) => (
                    <a
                      key={link.url}
                      href={link.url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-start gap-2 rounded-lg bg-surface px-2.5 py-2 text-xs hover:bg-brand-50"
                    >
                      <Search className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-500" />
                      <span>
                        <span className="block font-semibold text-ink">{link.label}</span>
                        <span className="block text-ink-muted">{link.description}</span>
                      </span>
                    </a>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* E. HR CONTACT DETAILS */}
          <div>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">
              HR / recruiter contact details
            </div>
            {hr.length ? (
              <div className="space-y-2">
                {hr.map((c: Contact) => (
                  <ContactCard key={c.id} contact={c} onDelete={(id) => remove.mutate(id)} />
                ))}
              </div>
            ) : (
              <div className="rounded-lg bg-plane px-3 py-2.5 text-sm">
                <div className="grid gap-1 sm:grid-cols-2">
                  <span className="text-ink-muted">Recruiter name: <span className="font-semibold text-ink">{NA}</span></span>
                  <span className="text-ink-muted">Email: <span className="font-semibold text-ink">{NA}</span></span>
                  <span className="text-ink-muted">Phone: <span className="font-semibold text-ink">{NA}</span></span>
                  <span className="text-ink-muted">LinkedIn: <span className="font-semibold text-ink">{NA}</span></span>
                </div>
              </div>
            )}
          </div>
        </>
      )}

      <AddContactModal job={job} open={addOpen} onClose={() => setAddOpen(false)} />
    </div>
  )
}

function MatchSection({ job }: { job: Job }) {
  const qc = useQueryClient()
  const rescore = useMutation({
    mutationFn: () => api.rescoreJob(job.id, true),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['job', job.id] })
    },
  })
  const components = job.match_breakdown?.components ?? {}

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-ink">Why this score</h3>
        <button className="btn-ghost" onClick={() => rescore.mutate()} disabled={rescore.isPending}>
          {rescore.isPending ? <Spinner /> : <Sparkles className="h-4 w-4" />} Re-score with AI
        </button>
      </div>

      {job.match_rationale && (
        <p className="rounded-xl2 bg-plane px-4 py-3 text-sm leading-relaxed text-ink">
          {job.match_rationale}
        </p>
      )}

      <div className="space-y-2.5">
        {Object.entries(components).map(([key, comp]) => (
          <div key={key} className="flex items-center gap-3 text-sm">
            <span className="w-36 shrink-0 text-ink-muted">{COMPONENT_LABELS[key] ?? key}</span>
            <div className="h-2 flex-1 overflow-hidden rounded-full bg-plane">
              {comp.evaluated && comp.score != null && (
                <div
                  className="h-full rounded-full"
                  style={{ width: `${comp.score}%`, background: 'var(--series-1)' }}
                />
              )}
            </div>
            <span className="tabular w-10 shrink-0 text-right font-semibold text-ink">
              {comp.evaluated && comp.score != null ? `${comp.score}%` : '—'}
            </span>
            <span className="w-44 shrink-0 truncate text-xs text-ink-faint" title={comp.detail?.note}>
              {comp.detail?.note ?? ''}
            </span>
          </div>
        ))}
      </div>

      {(job.match_breakdown?.strengths?.length ?? 0) > 0 && (
        <div>
          <div className="label">Strengths</div>
          <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
            {job.match_breakdown.strengths!.map((s) => <li key={s}>{s}</li>)}
          </ul>
        </div>
      )}
      {(job.match_breakdown?.gaps?.length ?? 0) > 0 && (
        <div>
          <div className="label">Gaps</div>
          <ul className="list-disc space-y-1 pl-5 text-sm text-ink-muted">
            {job.match_breakdown.gaps!.map((s) => <li key={s}>{s}</li>)}
          </ul>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <div className="label">Skills you have ({job.matched_skills.length})</div>
          <div className="flex flex-wrap gap-1.5">
            {job.matched_skills.length
              ? job.matched_skills.map((s) => (
                  <span key={s} className="chip border-brand-100 bg-brand-50 text-brand-700">{s}</span>
                ))
              : <span className="text-sm text-ink-faint">None</span>}
          </div>
        </div>
        <div>
          <div className="label">Skills to expect questions on ({job.missing_skills.length})</div>
          <div className="flex flex-wrap gap-1.5">
            {job.missing_skills.length
              ? job.missing_skills.map((s) => <span key={s} className="chip">{s}</span>)
              : <span className="text-sm text-ink-faint">None</span>}
          </div>
        </div>
      </div>

      <p className="text-xs text-ink-faint">
        Scored with {job.match_breakdown?.method === 'deterministic+ai'
          ? 'the rule engine blended 50/50 with an AI read of the full description'
          : 'the rule engine against the full job description'}.
      </p>
    </div>
  )
}

function TrackingSection({ job }: { job: Job }) {
  const qc = useQueryClient()
  const app = job.application
  const [notes, setNotes] = useState(app?.notes ?? '')
  const [followUp, setFollowUp] = useState(app?.follow_up_date ?? '')

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['jobs'] })
    qc.invalidateQueries({ queryKey: ['job', job.id] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }
  const setStatus = useMutation({
    mutationFn: (status: string) => api.setStatus(job.id, status),
    onSuccess: invalidate,
  })
  const save = useMutation({
    mutationFn: () => api.patchApplication(app!.id, {
      notes, follow_up_date: followUp || null,
    }),
    onSuccess: invalidate,
  })
  const { data: events } = useQuery({
    queryKey: ['app-events', app?.id],
    queryFn: () => api.applicationEvents(app!.id),
    enabled: Boolean(app?.id),
  })

  if (!app) {
    return (
      <div className="space-y-3">
        <h3 className="text-sm font-bold text-ink">Application tracking</h3>
        <p className="text-sm text-ink-muted">
          This job is not tracked yet. Set a status to start tracking it.
        </p>
        <StatusSelect value="interested" onChange={(s) => setStatus.mutate(s)} />
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <h3 className="text-sm font-bold text-ink">Application tracking</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label className="label">Status</label>
          <StatusSelect value={app.status} onChange={(s) => setStatus.mutate(s)} />
        </div>
        <div>
          <label className="label">Date applied</label>
          <div className="flex h-9 items-center text-sm text-ink">{formatDate(app.applied_at)}</div>
        </div>
        <div>
          <label className="label">Follow-up date</label>
          <input type="date" className="input h-9 py-0" value={followUp ?? ''}
                 onChange={(e) => setFollowUp(e.target.value)} />
        </div>
      </div>
      <div>
        <label className="label">Personal notes</label>
        <textarea className="input min-h-[80px]" value={notes} placeholder="Interview rounds, recruiter replies, referral status…"
                  onChange={(e) => setNotes(e.target.value)} />
      </div>
      <button className="btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
        {save.isPending && <Spinner />} Save notes & follow-up
      </button>

      {(events?.length ?? 0) > 0 && (
        <div>
          <div className="label">History</div>
          <ol className="space-y-1.5 border-l border-hair pl-4 text-sm">
            {events!.map((e) => (
              <li key={e.id} className="relative">
                <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-brand-300" />
                <span className="text-ink">{e.note}</span>
                <span className="ml-2 text-xs text-ink-faint">{formatDate(e.created_at)}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  )
}

export function JobDetail({
  job, open, onClose,
}: { job: Job | null; open: boolean; onClose: () => void }) {
  const [tab, setTab] = useState<'overview' | 'contacts' | 'match' | 'tracking'>('overview')
  const qc = useQueryClient()

  const { data: full } = useQuery({
    queryKey: ['job', job?.id],
    queryFn: () => api.job(job!.id),
    enabled: Boolean(job?.id) && open,
    initialData: job ?? undefined,
  })

  const checkLink = useMutation({
    mutationFn: () => api.checkLink(job!.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['job', job?.id] })
      qc.invalidateQueries({ queryKey: ['jobs'] })
    },
  })

  if (!job || !full) return null
  const applyLink = full.apply_url || full.url

  const tabs = [
    { key: 'overview', label: 'Overview' },
    { key: 'contacts', label: `Contacts (${full.referral_contacts.length + full.hr_contacts.length})` },
    { key: 'match', label: 'Match' },
    { key: 'tracking', label: 'Tracking' },
  ] as const

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-bold text-ink">{full.title}</h2>
            <MatchBadge score={full.match_score} category={full.match_category} />
          </div>
          <p className="mt-0.5 text-sm text-ink-muted">
            {full.company || NA} · {full.location || NA} · {full.source_label || full.source}
          </p>
        </div>
      }
    >
      <div className="mb-5 flex gap-1 border-b border-hair">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium transition-colors ${
              tab === t.key
                ? 'border-brand-500 text-brand-600'
                : 'border-transparent text-ink-muted hover:text-ink'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
            {[
              ['Salary', formatSalary(full.salary_min, full.salary_max, full.salary_currency, full.salary_text)],
              ['Experience', formatExperience(full)],
              ['Posted on', formatDate(full.posted_at)],
              ['Age', relativeDays(full.days_since_posted)],
              ['Last updated', formatDate(full.source_updated_at)],
              ['Discovered', formatDate(full.discovered_at)],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg bg-plane px-3 py-2">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">{label}</div>
                <div className="mt-0.5 font-medium text-ink">{value}</div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <a href={applyLink || undefined} target="_blank" rel="noreferrer"
               className="btn-primary" onClick={(e) => { if (!applyLink) e.preventDefault() }}>
              <ExternalLink className="h-4 w-4" /> Open & apply on {full.source_label || full.source}
            </a>
            <button className="btn-ghost" onClick={() => checkLink.mutate()} disabled={checkLink.isPending}>
              {checkLink.isPending ? <Spinner /> : <RefreshCw className="h-4 w-4" />} Check link
            </button>
            {full.link_status !== 'unchecked' && (
              <span className={`chip ${
                full.link_status === 'ok'
                  ? 'border-green-200 bg-green-50 text-state-goodInk'
                  : 'border-red-200 bg-red-50 text-state-critical'
              }`}>
                Link {full.link_status}
                {full.link_checked_at ? ` · ${formatDate(full.link_checked_at)}` : ''}
              </span>
            )}
          </div>

          {full.duplicate_sources.length > 0 && (
            <div className="rounded-xl2 border border-hair bg-plane p-3">
              <div className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-ink">
                <Link2 className="h-3.5 w-3.5" /> The same vacancy was also found on
              </div>
              <div className="flex flex-wrap gap-2">
                {full.duplicate_sources.map((d) => (
                  <a key={d.source} href={d.url} target="_blank" rel="noreferrer" className="chip link">
                    {d.label || d.source}
                  </a>
                ))}
              </div>
            </div>
          )}

          <div>
            <div className="label">Required skills from the description</div>
            <div className="flex flex-wrap gap-1.5">
              {full.skills.length
                ? full.skills.map((s) => <span key={s} className="chip">{s}</span>)
                : <span className="text-sm text-ink-faint">{NA}</span>}
            </div>
          </div>

          <div>
            <div className="label">Job description</div>
            <div className="max-h-[420px] overflow-y-auto whitespace-pre-wrap rounded-xl2 border border-hair bg-plane p-4 text-sm leading-relaxed text-ink">
              {full.description || full.description_summary || NA}
            </div>
          </div>
        </div>
      )}

      {tab === 'contacts' && <ContactsSection job={full} />}
      {tab === 'match' && <MatchSection job={full} />}
      {tab === 'tracking' && <TrackingSection job={full} />}

      <div className="mt-6 flex items-center gap-2 border-t border-hair pt-4 text-xs text-ink-faint">
        <Info className="h-3.5 w-3.5 shrink-0" />
        <span>
          <CalendarDays className="mr-1 inline h-3 w-3" />
          Job ID {full.id} · fetched from {full.source_label || full.source}
          {full.external_id ? ` · ref ${full.external_id}` : ''}
        </span>
      </div>
    </Drawer>
  )
}
