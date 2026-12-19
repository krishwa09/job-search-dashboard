import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { Download, Plus, RadioTower, Sparkles } from 'lucide-react'
import { api, downloadExport } from '../api/client'
import type { DiscoveryRun } from '../api/types'
import { JobBoard } from '../components/JobBoard'
import { Callout, Modal, PageHeader, Spinner } from '../components/ui'

function ImportJobModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const [form, setForm] = useState({
    url: '', title: '', company: '', location: '', description: '', salary_text: '',
  })
  const create = useMutation({
    mutationFn: () => api.importJob(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      setForm({ url: '', title: '', company: '', location: '', description: '', salary_text: '' })
      onClose()
    },
  })

  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      title="Import a job by link"
      footer={
        <>
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={create.isPending || !form.title || !form.url}
                  onClick={() => create.mutate()}>
            {create.isPending && <Spinner />} Import & score
          </button>
        </>
      }
    >
      <div className="space-y-3">
        <Callout tone="info">
          Found something on Naukri, LinkedIn, Instahyre or anywhere else? Paste the link and the
          job description here. It is scored against your resume, deduplicated and tracked exactly
          like an automatically discovered job.
        </Callout>
        <div>
          <label className="label">Job URL</label>
          <input className="input" placeholder="https://www.naukri.com/job-listings-…" value={form.url}
                 onChange={(e) => setForm({ ...form, url: e.target.value })} />
          <p className="mt-1 text-xs text-ink-faint">The source portal is detected from the link.</p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label">Job title</label>
            <input className="input" value={form.title}
                   onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div>
            <label className="label">Company</label>
            <input className="input" value={form.company}
                   onChange={(e) => setForm({ ...form, company: e.target.value })} />
          </div>
          <div>
            <label className="label">Location</label>
            <input className="input" value={form.location}
                   onChange={(e) => setForm({ ...form, location: e.target.value })} />
          </div>
          <div>
            <label className="label">Salary (as written)</label>
            <input className="input" placeholder="e.g. 16-22 LPA" value={form.salary_text}
                   onChange={(e) => setForm({ ...form, salary_text: e.target.value })} />
          </div>
        </div>
        <div>
          <label className="label">Job description (paste the full text)</label>
          <textarea className="input min-h-[160px]" value={form.description}
                    placeholder="Paste the requirements and responsibilities. The match score reads this, not just the title."
                    onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </div>
        {create.isError && <Callout tone="critical">{(create.error as Error).message}</Callout>}
      </div>
    </Modal>
  )
}

function DiscoverModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const qc = useQueryClient()
  const [days, setDays] = useState(7)
  const [limit, setLimit] = useState(50)
  const [result, setResult] = useState<DiscoveryRun | null>(null)
  const { data: settings } = useQuery({ queryKey: ['settings'], queryFn: api.settings, enabled: open })

  const run = useMutation({
    mutationFn: () => api.discover({ max_days_old: days, limit_per_provider: limit }),
    onSuccess: (data) => {
      setResult(data)
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      qc.invalidateQueries({ queryKey: ['filter-options'] })
    },
  })

  const active = (settings?.providers ?? []).filter((p) => p.enabled && p.configured)
  const dormant = (settings?.providers ?? []).filter((p) => p.requires_credentials && !p.configured)

  return (
    <Modal
      open={open}
      onClose={() => { setResult(null); onClose() }}
      wide
      title="Discover new jobs"
      footer={
        <>
          <button className="btn-ghost" onClick={() => { setResult(null); onClose() }}>Close</button>
          <button className="btn-primary" onClick={() => run.mutate()} disabled={run.isPending}>
            {run.isPending ? <Spinner /> : <RadioTower className="h-4 w-4" />}
            {run.isPending ? 'Searching…' : 'Run discovery'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label">Only jobs posted within</label>
            <select className="input" value={days} onChange={(e) => setDays(Number(e.target.value))}>
              <option value={1}>Last 24 hours</option>
              <option value={3}>Last 3 days</option>
              <option value={7}>Last week</option>
              <option value={30}>Last 30 days</option>
            </select>
          </div>
          <div>
            <label className="label">Max results per source</label>
            <input className="input" type="number" min={5} max={200} value={limit}
                   onChange={(e) => setLimit(Number(e.target.value))} />
          </div>
        </div>

        <div>
          <div className="label">Sources that will run ({active.length})</div>
          <div className="flex flex-wrap gap-1.5">
            {active.length
              ? active.map((p) => <span key={p.key} className="chip border-green-200 bg-green-50 text-state-goodInk">{p.label}</span>)
              : <span className="text-sm text-ink-muted">None configured. Add API keys in Settings.</span>}
          </div>
        </div>

        {dormant.length > 0 && (
          <Callout tone="info" title="Portals waiting on partner credentials">
            {dormant.map((p) => p.label).join(', ')} have no public job-search API. They activate the
            moment you add credentials in Settings. Until then, use <strong>Import by link</strong> to
            add individual postings from them.
          </Callout>
        )}

        {run.isError && <Callout tone="critical">{(run.error as Error).message}</Callout>}

        {result && (
          <div className="rounded-xl2 border border-hair bg-plane p-4">
            <div className="mb-3 flex gap-5 text-sm">
              <span><strong className="tabular text-lg">{result.fetched}</strong> fetched</span>
              <span><strong className="tabular text-lg text-state-goodInk">{result.inserted}</strong> new</span>
              <span><strong className="tabular text-lg">{result.duplicates}</strong> duplicates removed</span>
            </div>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-hair text-left text-xs uppercase text-ink-muted">
                  <th className="pb-1.5 font-semibold">Source</th>
                  <th className="pb-1.5 text-right font-semibold">Found</th>
                  <th className="pb-1.5 text-right font-semibold">Added</th>
                  <th className="pb-1.5 font-semibold">Result</th>
                </tr>
              </thead>
              <tbody>
                {result.provider_report.map((p) => (
                  <tr key={p.provider} className="border-b border-hair/50 last:border-0 align-top">
                    <td className="py-1.5 font-medium text-ink">{p.label ?? p.provider}</td>
                    <td className="tabular py-1.5 text-right">{p.fetched}</td>
                    <td className="tabular py-1.5 text-right font-semibold text-state-goodInk">{p.added}</td>
                    <td className="py-1.5 text-xs text-ink-muted">{p.message || p.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Modal>
  )
}

export default function DiscoverJobs() {
  const [params] = useSearchParams()
  const [discoverOpen, setDiscoverOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)

  return (
    <div>
      <PageHeader
        title="Discover Jobs"
        subtitle="Everything found for your resume across every connected source, newest and best-matched first."
        actions={
          <>
            <button className="btn-ghost" onClick={() => downloadExport(api.exportUrl('jobs', 'csv'), 'jobs.csv')}>
              <Download className="h-4 w-4" /> Export CSV
            </button>
            <button className="btn-ghost" onClick={() => setImportOpen(true)}>
              <Plus className="h-4 w-4" /> Import by link
            </button>
            <button className="btn-primary" onClick={() => setDiscoverOpen(true)}>
              <Sparkles className="h-4 w-4" /> Discover jobs
            </button>
          </>
        }
      />
      <JobBoard
        baseQuery={{}}
        initialFilters={{
          min_score: params.get('min_score') ?? '',
          posted_within_days: params.get('posted_within_days') ?? '',
        }}
        emptyTitle="No jobs match these filters yet"
        emptyBody={
          <>Run a discovery to pull in fresh postings, or import one by link. If you have just
          uploaded your resume, hit <strong>Discover jobs</strong> to get started.</>
        }
        emptyAction={
          <button className="btn-primary" onClick={() => setDiscoverOpen(true)}>
            <Sparkles className="h-4 w-4" /> Discover jobs
          </button>
        }
      />
      <DiscoverModal open={discoverOpen} onClose={() => setDiscoverOpen(false)} />
      <ImportJobModal open={importOpen} onClose={() => setImportOpen(false)} />
    </div>
  )
}
