import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle, CheckCircle2, Database, Download, ExternalLink, Key, Save, Sparkles,
} from 'lucide-react'
import { api, downloadExport } from '../api/client'
import { CardSection } from '../components/charts'
import { Callout, PageHeader, Spinner } from '../components/ui'

const LOCATION_POLICIES = [
  { value: 'india_or_open_remote', label: 'India + remote open to India (recommended)' },
  { value: 'india_only', label: 'Strictly India locations only' },
  { value: 'india_or_any_remote', label: 'India + any remote role' },
  { value: 'off', label: 'Off — keep jobs worldwide' },
]

const GROUPS: {
  title: string; blurb: string
  keys: { key: string; label: string; help?: string; options?: { value: string; label: string }[] }[]
}[] = [
  {
    title: 'Where you want to work',
    blurb: 'Applied as jobs are discovered. Anything outside the filter is never saved, and the discovery report says how many were dropped and why.',
    keys: [
      {
        key: 'JOB_LOCATION_POLICY',
        label: 'Location filter',
        options: LOCATION_POLICIES,
        help: 'The free remote boards are worldwide, so without this your list fills with US and EU roles.',
      },
    ],
  },
  {
    title: 'AI (resume parsing & match rationale)',
    blurb: 'Optional. Without a key the app uses its built-in extractor and rule-based matcher — everything still works.',
    keys: [
      { key: 'OPENAI_API_KEY', label: 'OpenAI API key', help: 'Also works with any OpenAI-compatible endpoint.' },
      { key: 'OPENAI_MODEL', label: 'Model', help: 'Default: gpt-4o-mini' },
    ],
  },
  {
    title: 'Job sources with a free API key',
    blurb: 'These two carry the India-specific load. Both issue free keys.',
    keys: [
      { key: 'ADZUNA_APP_ID', label: 'Adzuna app ID' },
      { key: 'ADZUNA_APP_KEY', label: 'Adzuna app key' },
      { key: 'ADZUNA_COUNTRY', label: 'Adzuna country code', help: 'in = India' },
      { key: 'JOOBLE_API_KEY', label: 'Jooble API key' },
      { key: 'THEMUSE_API_KEY', label: 'The Muse API key (optional)' },
    ],
  },
  {
    title: 'Portals requiring a partner agreement',
    blurb: 'Naukri, Foundit, Instahyre, Indeed and LinkedIn publish no open job-search API. These adapters are built and dormant — paste in credentials issued by the portal and they go live immediately. Nothing here scrapes or bypasses a login.',
    keys: [
      { key: 'NAUKRI_API_BASE', label: 'Naukri endpoint URL' },
      { key: 'NAUKRI_API_KEY', label: 'Naukri API key' },
      { key: 'FOUNDIT_API_BASE', label: 'Foundit endpoint URL' },
      { key: 'FOUNDIT_API_KEY', label: 'Foundit API key' },
      { key: 'INSTAHYRE_API_BASE', label: 'Instahyre endpoint URL' },
      { key: 'INSTAHYRE_API_KEY', label: 'Instahyre API key' },
      { key: 'INDEED_API_BASE', label: 'Indeed endpoint URL' },
      { key: 'INDEED_PUBLISHER_ID', label: 'Indeed publisher / API key' },
      { key: 'LINKEDIN_API_BASE', label: 'LinkedIn endpoint URL' },
      { key: 'LINKEDIN_ACCESS_TOKEN', label: 'LinkedIn access token' },
    ],
  },
  {
    title: 'Contact lookup (referral & HR details)',
    blurb: 'All optional and all paid third parties. They return only publicly available professional data. With none connected, contact fields read "Not Available" rather than being guessed.',
    keys: [
      { key: 'PROXYCURL_API_KEY', label: 'Proxycurl API key', help: 'LinkedIn employee listings for referral contacts.' },
      { key: 'PDL_API_KEY', label: 'People Data Labs API key', help: 'Person search by company and title.' },
      { key: 'HUNTER_API_KEY', label: 'Hunter.io API key', help: 'Public recruiter / HR email addresses by company.' },
    ],
  },
]

export default function Settings() {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: ['settings'], queryFn: api.settings })
  const [values, setValues] = useState<Record<string, string>>({})
  const [saved, setSaved] = useState(false)

  useEffect(() => { if (data) setValues(data.values) }, [data])

  const save = useMutation({
    mutationFn: () => api.updateSettings(values),
    onSuccess: (next) => {
      setValues(next.values)
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
      qc.invalidateQueries({ queryKey: ['settings'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  if (isLoading || !data) {
    return <div className="flex items-center gap-2 text-sm text-ink-muted"><Spinner /> Loading settings…</div>
  }

  return (
    <div>
      <PageHeader
        title="Settings"
        subtitle="Connect job sources, the AI extractor and contact-lookup providers. Keys are stored in your own database."
        actions={
          <button className="btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
            {save.isPending ? <Spinner /> : <Save className="h-4 w-4" />} Save settings
          </button>
        }
      />

      {saved && <div className="mb-5"><Callout tone="good">Settings saved.</Callout></div>}
      {save.isError && (
        <div className="mb-5"><Callout tone="critical">{(save.error as Error).message}</Callout></div>
      )}

      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        <div className="card flex items-center gap-3 p-4">
          <Database className="h-5 w-5 shrink-0 text-brand-500" />
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Database</div>
            <div className="text-sm font-medium text-ink">{data.database}</div>
          </div>
        </div>
        <div className="card flex items-center gap-3 p-4">
          <Sparkles className="h-5 w-5 shrink-0 text-brand-500" />
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-ink-muted">AI matching</div>
            <div className="text-sm font-medium text-ink">{data.ai_enabled ? 'Enabled' : 'Rule engine only'}</div>
          </div>
        </div>
        <div className="card flex items-center gap-3 p-4">
          <CheckCircle2 className="h-5 w-5 shrink-0 text-brand-500" />
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Daily discovery</div>
            <div className="text-sm font-medium text-ink">
              {data.discovery_enabled ? `Every day at ${data.discovery_time} UTC` : 'Disabled'}
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          {GROUPS.map((group) => (
            <CardSection key={group.title} title={group.title} subtitle={group.blurb}>
              <div className="grid gap-3 sm:grid-cols-2">
                {group.keys.map(({ key, label, help, options }) => (
                  <div key={key} className={options ? 'sm:col-span-2' : undefined}>
                    <label className="label" htmlFor={key}>{label}</label>
                    {options ? (
                      <select
                        id={key}
                        className="input"
                        value={values[key] || options[0].value}
                        onChange={(e) => setValues({ ...values, [key]: e.target.value })}
                      >
                        {options.map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        id={key}
                        className="input font-mono text-xs"
                        value={values[key] ?? ''}
                        placeholder={data.secrets_set[key] ? 'Saved' : 'Not set'}
                        onChange={(e) => setValues({ ...values, [key]: e.target.value })}
                      />
                    )}
                    {help && <p className="mt-1 text-xs text-ink-faint">{help}</p>}
                  </div>
                ))}
              </div>
            </CardSection>
          ))}

          <CardSection title="Export everything"
                       subtitle="Jobs, applications and contacts, as CSV or one Excel workbook.">
            <div className="flex flex-wrap gap-2">
              <button className="btn-ghost" onClick={() => downloadExport(api.exportUrl('jobs', 'csv'), 'jobs.csv')}>
                <Download className="h-4 w-4" /> Jobs CSV
              </button>
              <button className="btn-ghost"
                      onClick={() => downloadExport(api.exportUrl('applications', 'csv'), 'applications.csv')}>
                <Download className="h-4 w-4" /> Applications CSV
              </button>
              <button className="btn-ghost" onClick={() => downloadExport(api.exportUrl('contacts', 'csv'), 'contacts.csv')}>
                <Download className="h-4 w-4" /> Contacts CSV
              </button>
              <button className="btn-primary" onClick={() => downloadExport(api.exportUrl('all'), 'job_search_export.xlsx')}>
                <Download className="h-4 w-4" /> Everything (Excel)
              </button>
            </div>
          </CardSection>
        </div>

        <div>
          <CardSection title="Job source status">
            <ul className="space-y-3">
              {data.providers.map((p) => (
                <li key={p.key} className="border-b border-hair pb-3 last:border-0 last:pb-0">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-semibold text-ink">{p.label}</span>
                    {p.configured ? (
                      <span className="chip shrink-0 border-green-200 bg-green-50 text-state-goodInk">
                        <CheckCircle2 className="h-3 w-3" /> Active
                      </span>
                    ) : (
                      <span className="chip shrink-0 border-amber-200 bg-amber-50 text-amber-800">
                        <AlertTriangle className="h-3 w-3" />
                        {p.requires_credentials ? 'Needs partner access' : 'Needs a key'}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                    {p.access_note || p.region_note}
                  </p>
                  {p.missing_credentials.length > 0 && (
                    <p className="mt-1 flex flex-wrap items-center gap-1 text-[11px] text-ink-faint">
                      <Key className="h-3 w-3" />
                      {p.missing_credentials.join(', ')}
                    </p>
                  )}
                  {p.docs_url && (
                    <a href={p.docs_url} target="_blank" rel="noreferrer"
                       className="link mt-1 inline-flex items-center gap-1 text-xs">
                      <ExternalLink className="h-3 w-3" /> Get access
                    </a>
                  )}
                </li>
              ))}
            </ul>
          </CardSection>
        </div>
      </div>
    </div>
  )
}
