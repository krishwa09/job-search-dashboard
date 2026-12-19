import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { Download, ExternalLink, Mail, Phone, SearchX, Users } from 'lucide-react'
import { api, downloadExport } from '../api/client'
import type { Job } from '../api/types'
import { JobDetail } from '../components/JobDetail'
import { StatusPill } from '../components/StatusSelect'
import { EmptyState, PageHeader, Spinner } from '../components/ui'
import { NA, STATUS_META, formatDate } from '../lib/format'

export default function AppliedJobs() {
  const [params, setParams] = useSearchParams()
  const statusFilter = params.get('status') ?? ''
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<'applied' | 'company' | 'match' | 'followup'>('applied')
  const [selected, setSelected] = useState<Job | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['jobs', 'applied', statusFilter],
    queryFn: () => api.jobs(
      statusFilter ? { status: statusFilter, page_size: 100 } : { applied: true, page_size: 100 },
    ),
  })

  const rows = useMemo(() => {
    let items = data?.items ?? []
    if (search) {
      const q = search.toLowerCase()
      items = items.filter(
        (j) => j.title.toLowerCase().includes(q) || j.company.toLowerCase().includes(q),
      )
    }
    const sorted = [...items]
    sorted.sort((a, b) => {
      if (sort === 'company') return a.company.localeCompare(b.company)
      if (sort === 'match') return (b.match_score ?? 0) - (a.match_score ?? 0)
      if (sort === 'followup') {
        const av = a.application?.follow_up_date ?? '9999'
        const bv = b.application?.follow_up_date ?? '9999'
        return av.localeCompare(bv)
      }
      return (b.application?.applied_at ?? '').localeCompare(a.application?.applied_at ?? '')
    })
    return sorted
  }, [data, search, sort])

  return (
    <div>
      <PageHeader
        title="Applied Jobs"
        subtitle="Every application you have submitted, with the link, HR details and referral contacts preserved."
        actions={
          <>
            <button className="btn-ghost"
                    onClick={() => downloadExport(api.exportUrl('applications', 'csv'), 'applications.csv')}>
              <Download className="h-4 w-4" /> CSV
            </button>
            <button className="btn-primary"
                    onClick={() => downloadExport(api.exportUrl('applications', 'xlsx'), 'applications.xlsx')}>
              <Download className="h-4 w-4" /> Excel
            </button>
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input className="input max-w-xs" placeholder="Search company or title…"
               value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="input h-[38px] w-auto py-0" value={statusFilter}
                onChange={(e) => {
                  const next = new URLSearchParams(params)
                  if (e.target.value) next.set('status', e.target.value)
                  else next.delete('status')
                  setParams(next)
                }}>
          <option value="">All applications</option>
          {Object.entries(STATUS_META).map(([key, meta]) => (
            <option key={key} value={key}>{meta.label}</option>
          ))}
        </select>
        <select className="input h-[38px] w-auto py-0" value={sort}
                onChange={(e) => setSort(e.target.value as typeof sort)}>
          <option value="applied">Sort: date applied</option>
          <option value="followup">Sort: follow-up date</option>
          <option value="company">Sort: company</option>
          <option value="match">Sort: match score</option>
        </select>
        <span className="ml-auto text-sm text-ink-muted">
          {isLoading ? <Spinner /> : `${rows.length} ${rows.length === 1 ? 'application' : 'applications'}`}
        </span>
      </div>

      {rows.length === 0 && !isLoading ? (
        <EmptyState
          icon={<SearchX className="h-8 w-8" />}
          title="No applications yet"
          body="Tick Mark as Applied on any job and it moves here automatically, keeping the link, HR contacts and referral contacts with it."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[1080px] text-sm">
            <thead>
              <tr className="border-b border-hair bg-plane text-left text-xs uppercase tracking-wide text-ink-muted">
                <th className="px-4 py-2.5 font-semibold">Company</th>
                <th className="px-4 py-2.5 font-semibold">Job title</th>
                <th className="px-4 py-2.5 font-semibold">Date applied</th>
                <th className="px-4 py-2.5 font-semibold">Opening date</th>
                <th className="px-4 py-2.5 font-semibold">Status</th>
                <th className="px-4 py-2.5 font-semibold">Follow-up</th>
                <th className="px-4 py-2.5 font-semibold">HR contact</th>
                <th className="px-4 py-2.5 font-semibold">Referrals</th>
                <th className="px-4 py-2.5 font-semibold">Link</th>
                <th className="px-4 py-2.5 font-semibold">Notes</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((job) => {
                const hr = job.hr_contacts[0]
                return (
                  <tr key={job.id} className="border-b border-hair/60 align-top last:border-0 hover:bg-plane/60">
                    <td className="px-4 py-3 font-medium text-ink">{job.company || NA}</td>
                    <td className="px-4 py-3">
                      <button onClick={() => setSelected(job)} className="text-left font-medium text-ink hover:text-brand-600">
                        {job.title}
                      </button>
                      <div className="text-xs text-ink-faint">
                        {job.location || NA} · {job.source_label || job.source}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-ink-muted">{formatDate(job.application?.applied_at)}</td>
                    <td className="px-4 py-3 text-ink-muted">
                      {formatDate(job.posted_at)}
                      {job.days_since_posted != null && (
                        <div className="text-xs text-ink-faint">{job.days_since_posted}d old</div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {job.application ? <StatusPill status={job.application.status} /> : NA}
                    </td>
                    <td className="px-4 py-3 text-ink-muted">
                      {job.application?.follow_up_date
                        ? formatDate(job.application.follow_up_date)
                        : <span className="text-ink-faint">{NA}</span>}
                    </td>
                    <td className="px-4 py-3">
                      {hr ? (
                        <div className="space-y-0.5 text-xs">
                          <div className="font-medium text-ink">{hr.full_name || NA}</div>
                          {hr.email
                            ? <a href={`mailto:${hr.email}`} className="link inline-flex items-center gap-1">
                                <Mail className="h-3 w-3" />{hr.email}
                              </a>
                            : <div className="text-ink-faint">Email: {NA}</div>}
                          {hr.phone
                            ? <a href={`tel:${hr.phone}`} className="link inline-flex items-center gap-1">
                                <Phone className="h-3 w-3" />{hr.phone}
                              </a>
                            : <div className="text-ink-faint">Phone: {NA}</div>}
                        </div>
                      ) : (
                        <span className="text-xs text-ink-faint">{NA}</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {job.referral_contacts.length ? (
                        <button onClick={() => setSelected(job)}
                                className="inline-flex items-center gap-1 text-xs link">
                          <Users className="h-3 w-3" /> {job.referral_contacts.length} saved
                        </button>
                      ) : (
                        <span className="text-xs text-ink-faint">{NA}</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {(job.apply_url || job.url) ? (
                        <a href={job.apply_url || job.url} target="_blank" rel="noreferrer"
                           className="link inline-flex items-center gap-1 text-xs">
                          <ExternalLink className="h-3 w-3" /> Open
                        </a>
                      ) : <span className="text-xs text-ink-faint">{NA}</span>}
                    </td>
                    <td className="max-w-[200px] px-4 py-3 text-xs text-ink-muted">
                      {job.application?.notes
                        ? <span className="line-clamp-3">{job.application.notes}</span>
                        : <span className="text-ink-faint">—</span>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      <JobDetail job={selected} open={Boolean(selected)} onClose={() => setSelected(null)} />
    </div>
  )
}
