import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import {
  Briefcase, CalendarClock, CheckCircle2, Clock, Send, Sparkles, UserRound, Users,
} from 'lucide-react'
import { api } from '../api/client'
import { BarList, CardSection, MatchBandBar, StatTile, TrendChart } from '../components/charts'
import { Callout, PageHeader, Spinner } from '../components/ui'
import { STATUS_META, formatDate } from '../lib/format'

export default function Dashboard() {
  const navigate = useNavigate()
  const { data, isLoading } = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard })

  if (isLoading || !data) {
    return <div className="flex items-center gap-2 text-sm text-ink-muted"><Spinner /> Loading dashboard…</div>
  }

  const scored = data.excellent + data.good + data.moderate + data.low
  const statusRows = Object.entries(data.status_counts)
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1])
    .map(([key, n]) => ({
      label: STATUS_META[key]?.label ?? key,
      value: n,
      onClick: () => navigate(`/applied?status=${key}`),
    }))
  const sourceRows = Object.entries(data.source_counts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8)
    .map(([label, value]) => ({ label, value }))

  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle={`${data.discovery_sources_note}. ${data.ai_enabled ? 'AI matching is on.' : 'AI matching is off — using the built-in rule engine.'}`}
        actions={<Link to="/discover" className="btn-primary"><Sparkles className="h-4 w-4" /> Discover jobs</Link>}
      />

      {!data.profile_ready && (
        <div className="mb-5">
          <Callout tone="warning" title="Your profile is not ready yet">
            Upload a resume on <Link to="/resume" className="link font-semibold">My Resume</Link> so
            job discovery and match scoring know what to look for.
          </Callout>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Total jobs discovered" value={data.total_jobs} icon={<Briefcase className="h-4 w-4" />}
                  tone="brand" onClick={() => navigate('/discover')} />
        <StatTile label="New jobs today" value={data.new_jobs_today} icon={<Clock className="h-4 w-4" />}
                  hint="Posted in the last 24 hours" onClick={() => navigate('/discover?posted_within_days=1')} />
        <StatTile label="Matching my resume" value={data.matching_jobs} icon={<Sparkles className="h-4 w-4" />}
                  hint="Scored 60% or above" tone="good" onClick={() => navigate('/discover?min_score=60')} />
        <StatTile label="Shortlisted" value={data.shortlisted} icon={<CheckCircle2 className="h-4 w-4" />}
                  onClick={() => navigate('/shortlisted')} />
        <StatTile label="Applications submitted" value={data.applications_submitted} icon={<Send className="h-4 w-4" />}
                  tone="brand" onClick={() => navigate('/applied')} />
        <StatTile label="Referral contacts" value={data.referral_contacts} icon={<Users className="h-4 w-4" />}
                  onClick={() => navigate('/linkedin-contacts')} />
        <StatTile label="HR contacts" value={data.hr_contacts} icon={<UserRound className="h-4 w-4" />}
                  onClick={() => navigate('/hr-recruiters')} />
        <StatTile label="Interviews scheduled" value={data.interviews_scheduled} icon={<CalendarClock className="h-4 w-4" />}
                  tone="good" onClick={() => navigate('/applied?status=interview_scheduled')} />
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <CardSection
          title="Applications submitted"
          subtitle="Last 30 days"
          className="lg:col-span-2"
        >
          <TrendChart data={data.applications_over_time} />
        </CardSection>

        <CardSection title="Resume match quality" subtitle={`${scored} jobs scored`}>
          <MatchBandBar
            total={scored}
            bands={[
              { label: 'Excellent Match (90–100%)', count: data.excellent, token: 'var(--ordinal-1)' },
              { label: 'Good Match (75–89%)', count: data.good, token: 'var(--ordinal-2)' },
              { label: 'Moderate Match (60–74%)', count: data.moderate, token: 'var(--ordinal-3)' },
              { label: 'Low Match (below 60%)', count: data.low, token: 'var(--ordinal-4)' },
            ]}
          />
        </CardSection>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <CardSection title="Pipeline by status" subtitle="Click a row to filter">
          <BarList rows={statusRows} emptyText="No jobs are being tracked yet." />
        </CardSection>

        <CardSection title="Where jobs came from" subtitle="Source portal">
          <BarList rows={sourceRows} emptyText="Run a discovery to populate this." />
        </CardSection>

        <CardSection title="Upcoming follow-ups">
          {data.upcoming_followups.length ? (
            <ul className="space-y-2.5">
              {data.upcoming_followups.map((f) => (
                <li key={f.application_id} className="flex items-start justify-between gap-3 text-sm">
                  <div className="min-w-0">
                    <div className="truncate font-medium text-ink">{f.title}</div>
                    <div className="truncate text-xs text-ink-muted">{f.company}</div>
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="text-xs font-semibold text-ink">{formatDate(f.follow_up_date)}</div>
                    <div className="text-xs text-ink-faint">
                      {f.days_away === 0 ? 'Today' : `in ${f.days_away}d`}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-ink-muted">
              No follow-ups scheduled. Set one on any applied job to see it here.
            </p>
          )}
        </CardSection>
      </div>

      {data.recent_runs.length > 0 && (
        <div className="mt-5">
          <CardSection title="Recent discovery runs">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-hair text-left text-xs uppercase tracking-wide text-ink-muted">
                    <th className="pb-2 font-semibold">Started</th>
                    <th className="pb-2 font-semibold">Trigger</th>
                    <th className="pb-2 text-right font-semibold">Fetched</th>
                    <th className="pb-2 text-right font-semibold">New</th>
                    <th className="pb-2 text-right font-semibold">Duplicates</th>
                    <th className="pb-2 font-semibold">Sources</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_runs.map((run) => (
                    <tr key={run.id} className="border-b border-hair/60 last:border-0">
                      <td className="py-2 text-ink">{formatDate(run.started_at)}</td>
                      <td className="py-2 text-ink-muted capitalize">{run.trigger}</td>
                      <td className="tabular py-2 text-right text-ink">{run.fetched}</td>
                      <td className="tabular py-2 text-right font-semibold text-state-goodInk">{run.inserted}</td>
                      <td className="tabular py-2 text-right text-ink-muted">{run.duplicates}</td>
                      <td className="py-2 text-xs text-ink-muted">
                        {run.provider_report.filter((p) => p.status === 'ok').map((p) => p.label ?? p.provider).join(', ') || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardSection>
        </div>
      )}
    </div>
  )
}
