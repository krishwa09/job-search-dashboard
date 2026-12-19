import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Filter, SearchX, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { api } from '../api/client'
import type { JobQuery } from '../api/client'
import type { Job } from '../api/types'
import { JobCard } from './JobCard'
import { JobDetail } from './JobDetail'
import { EmptyState, Spinner } from './ui'

export interface BoardFilters {
  search: string; company: string; location: string; source: string
  skills: string[]; min_score: string; category: string
  posted_within_days: string; min_experience: string; max_experience: string
  min_salary: string; remote_only: boolean; sort: string
}

export const EMPTY_FILTERS: BoardFilters = {
  search: '', company: '', location: '', source: '', skills: [],
  min_score: '', category: '', posted_within_days: '', min_experience: '',
  max_experience: '', min_salary: '', remote_only: false, sort: 'match',
}

function toQuery(f: BoardFilters, base: JobQuery, page: number): JobQuery {
  return {
    ...base,
    page,
    page_size: 20,
    sort: f.sort,
    search: f.search || undefined,
    company: f.company || undefined,
    location: f.location || undefined,
    source: f.source || undefined,
    skills: f.skills.length ? f.skills : undefined,
    min_score: f.min_score ? Number(f.min_score) : undefined,
    category: f.category || undefined,
    posted_within_days: f.posted_within_days ? Number(f.posted_within_days) : undefined,
    min_experience: f.min_experience ? Number(f.min_experience) : undefined,
    max_experience: f.max_experience ? Number(f.max_experience) : undefined,
    min_salary: f.min_salary ? Number(f.min_salary) : undefined,
    remote_only: f.remote_only || undefined,
  }
}

export function JobBoard({
  baseQuery, emptyTitle, emptyBody, emptyAction, toolbar, initialFilters,
}: {
  baseQuery: JobQuery
  emptyTitle: string
  emptyBody?: ReactNode
  emptyAction?: ReactNode
  toolbar?: ReactNode
  initialFilters?: Partial<BoardFilters>
}) {
  const [filters, setFilters] = useState<BoardFilters>({ ...EMPTY_FILTERS, ...initialFilters })
  const [page, setPage] = useState(1)
  const [showFilters, setShowFilters] = useState(false)
  const [selected, setSelected] = useState<Job | null>(null)

  const query = useMemo(() => toQuery(filters, baseQuery, page), [filters, baseQuery, page])
  const { data, isFetching } = useQuery({
    queryKey: ['jobs', query],
    queryFn: () => api.jobs(query),
    placeholderData: (prev) => prev,
  })
  const { data: options } = useQuery({ queryKey: ['filter-options'], queryFn: api.filterOptions })

  const update = (patch: Partial<BoardFilters>) => {
    setFilters((f) => ({ ...f, ...patch }))
    setPage(1)
  }

  const activeCount = [
    filters.search, filters.company, filters.location, filters.source,
    filters.min_score, filters.category, filters.posted_within_days,
    filters.min_experience, filters.max_experience, filters.min_salary,
  ].filter(Boolean).length + filters.skills.length + (filters.remote_only ? 1 : 0)

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[200px] flex-1">
          <input
            className="input pr-8"
            placeholder="Search title, company or description…"
            value={filters.search}
            onChange={(e) => update({ search: e.target.value })}
          />
          {filters.search && (
            <button onClick={() => update({ search: '' })}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-ink-faint hover:text-ink"
                    aria-label="Clear search">
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        <select className="input h-[38px] w-auto py-0" value={filters.sort}
                onChange={(e) => update({ sort: e.target.value })} aria-label="Sort by">
          <option value="match">Best match</option>
          <option value="newest">Newest posting</option>
          <option value="discovered">Recently discovered</option>
          <option value="salary">Highest salary</option>
          <option value="company">Company A–Z</option>
        </select>
        <button className="btn-ghost" onClick={() => setShowFilters((v) => !v)}>
          <Filter className="h-4 w-4" /> Filters
          {activeCount > 0 && (
            <span className="ml-0.5 rounded-full bg-brand-500 px-1.5 text-[11px] font-bold text-white">
              {activeCount}
            </span>
          )}
        </button>
        {toolbar}
      </div>

      {showFilters && (
        <div className="card mb-4 animate-fade-up p-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="label">Company</label>
              <input className="input" list="companies" value={filters.company}
                     onChange={(e) => update({ company: e.target.value })} />
              <datalist id="companies">
                {(options?.companies ?? []).map((c) => <option key={c.value} value={c.value} />)}
              </datalist>
            </div>
            <div>
              <label className="label">Location</label>
              <input className="input" list="locations" value={filters.location}
                     onChange={(e) => update({ location: e.target.value })} />
              <datalist id="locations">
                {(options?.locations ?? []).map((l) => <option key={l.value} value={l.value} />)}
              </datalist>
            </div>
            <div>
              <label className="label">Source portal</label>
              <select className="input" value={filters.source}
                      onChange={(e) => update({ source: e.target.value })}>
                <option value="">All sources</option>
                {(options?.sources ?? []).map((s) => (
                  <option key={s.value} value={s.value}>{s.label} ({s.count})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label">Match quality</label>
              <select className="input" value={filters.category}
                      onChange={(e) => update({ category: e.target.value })}>
                <option value="">Any match</option>
                <option value="Excellent Match">Excellent (90–100%)</option>
                <option value="Good Match">Good (75–89%)</option>
                <option value="Moderate Match">Moderate (60–74%)</option>
                <option value="Low Match">Low (below 60%)</option>
              </select>
            </div>
            <div>
              <label className="label">Posted within</label>
              <select className="input" value={filters.posted_within_days}
                      onChange={(e) => update({ posted_within_days: e.target.value })}>
                <option value="">Any time</option>
                <option value="1">Last 24 hours</option>
                <option value="3">Last 3 days</option>
                <option value="7">Last week</option>
                <option value="30">Last 30 days</option>
              </select>
            </div>
            <div>
              <label className="label">Experience required (years)</label>
              <div className="flex gap-2">
                <input className="input" type="number" min={0} placeholder="Min" value={filters.min_experience}
                       onChange={(e) => update({ min_experience: e.target.value })} />
                <input className="input" type="number" min={0} placeholder="Max" value={filters.max_experience}
                       onChange={(e) => update({ max_experience: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="label">Minimum salary (₹ per year)</label>
              <input className="input" type="number" min={0} step={100000} placeholder="e.g. 1500000"
                     value={filters.min_salary}
                     onChange={(e) => update({ min_salary: e.target.value })} />
            </div>
            <div>
              <label className="label">Skill</label>
              <select className="input"
                      value=""
                      onChange={(e) => {
                        if (e.target.value) update({ skills: [...filters.skills, e.target.value] })
                      }}>
                <option value="">Add a skill filter…</option>
                {(options?.skills ?? [])
                  .filter((s) => !filters.skills.includes(s.value))
                  .map((s) => <option key={s.value} value={s.value}>{s.value} ({s.count})</option>)}
              </select>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2 text-sm text-ink">
              <input type="checkbox" checked={filters.remote_only}
                     onChange={(e) => update({ remote_only: e.target.checked })}
                     className="h-4 w-4 rounded border-rule text-brand-500 focus:ring-brand-500" />
              Remote only
            </label>
            {filters.skills.map((s) => (
              <span key={s} className="chip border-brand-100 bg-brand-50 text-brand-700">
                {s}
                <button onClick={() => update({ skills: filters.skills.filter((x) => x !== s) })}
                        aria-label={`Remove ${s} filter`}>
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
            {activeCount > 0 && (
              <button className="btn-subtle ml-auto" onClick={() => { setFilters({ ...EMPTY_FILTERS, sort: filters.sort }); setPage(1) }}>
                Clear all filters
              </button>
            )}
          </div>
        </div>
      )}

      <div className="mb-3 flex items-center justify-between text-sm text-ink-muted">
        <span>
          {data ? `${data.total} ${data.total === 1 ? 'job' : 'jobs'}` : 'Loading…'}
          {isFetching && <Spinner className="ml-2 inline h-3.5 w-3.5" />}
        </span>
        {data && data.pages > 1 && (
          <span className="tabular">Page {data.page} of {data.pages}</span>
        )}
      </div>

      {data && data.items.length === 0 ? (
        <EmptyState icon={<SearchX className="h-8 w-8" />} title={emptyTitle} body={emptyBody} action={emptyAction} />
      ) : (
        <div className="space-y-3">
          {(data?.items ?? []).map((job) => (
            <JobCard key={job.id} job={job} onOpen={setSelected} />
          ))}
        </div>
      )}

      {data && data.pages > 1 && (
        <div className="mt-5 flex items-center justify-center gap-2">
          <button className="btn-ghost" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            <ChevronLeft className="h-4 w-4" /> Previous
          </button>
          <span className="tabular px-2 text-sm text-ink-muted">{page} / {data.pages}</span>
          <button className="btn-ghost" disabled={page >= data.pages} onClick={() => setPage((p) => p + 1)}>
            Next <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}

      <JobDetail job={selected} open={Boolean(selected)} onClose={() => setSelected(null)} />
    </div>
  )
}
