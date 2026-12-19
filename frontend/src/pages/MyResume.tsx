import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  CheckCircle2, Download, FileText, RefreshCw, Trash2, Upload,
} from 'lucide-react'
import { api } from '../api/client'
import type { ResumeUploadResult } from '../api/types'
import { Callout, PageHeader, Spinner } from '../components/ui'
import { CardSection } from '../components/charts'
import { formatDate } from '../lib/format'

export default function MyResume() {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [result, setResult] = useState<ResumeUploadResult | null>(null)

  const { data: resumes } = useQuery({ queryKey: ['resumes'], queryFn: api.resumes })
  const { data: profile } = useQuery({ queryKey: ['profile'], queryFn: api.profile })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['resumes'] })
    qc.invalidateQueries({ queryKey: ['profile'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadResume(file),
    onSuccess: (data) => { setResult(data); invalidate() },
  })
  const reparse = useMutation({
    mutationFn: (id: number) => api.reparseResume(id),
    onSuccess: (data) => { setResult(data); invalidate() },
  })
  const activate = useMutation({
    mutationFn: (id: number) => api.activateResume(id),
    onSuccess: invalidate,
  })
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteResume(id),
    onSuccess: invalidate,
  })

  const active = (resumes ?? []).find((r) => r.is_active)

  const handleFiles = (files: FileList | null) => {
    const file = files?.[0]
    if (file) upload.mutate(file)
  }

  return (
    <div>
      <PageHeader
        title="My Resume"
        subtitle="Upload once. Every search, filter and match score is driven by this file until you replace it."
      />

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-5">
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => { e.preventDefault(); setDragging(false); handleFiles(e.dataTransfer.files) }}
            className={`card flex flex-col items-center justify-center border-2 border-dashed px-6 py-12 text-center transition-colors ${
              dragging ? 'border-brand-500 bg-brand-50' : 'border-hair'
            }`}
          >
            <Upload className="mb-3 h-8 w-8 text-ink-faint" />
            <h3 className="text-base font-semibold text-ink">
              {active ? 'Replace your resume' : 'Upload your resume'}
            </h3>
            <p className="mt-1 max-w-md text-sm text-ink-muted">
              PDF or DOCX, up to 10 MB. Your skills, roles, experience, education and projects are
              extracted automatically — and you can correct anything afterwards.
            </p>
            <input ref={fileRef} type="file" accept=".pdf,.docx,.txt" className="hidden"
                   onChange={(e) => handleFiles(e.target.files)} />
            <button className="btn-primary mt-5" onClick={() => fileRef.current?.click()}
                    disabled={upload.isPending}>
              {upload.isPending ? <Spinner /> : <Upload className="h-4 w-4" />}
              {upload.isPending ? 'Reading your resume…' : 'Choose a file'}
            </button>
          </div>

          {upload.isError && <Callout tone="critical">{(upload.error as Error).message}</Callout>}

          {result && (
            <>
              <Callout tone="good" title={`Parsed with the ${result.ai_used ? 'AI extractor' : 'built-in extractor'}`}>
                Found {result.profile.skills.length} skills, {result.profile.target_roles.length} target
                roles and {result.profile.total_experience_years} years of experience.{' '}
                <Link to="/profile" className="link font-semibold">Review and edit your profile →</Link>
              </Callout>
              {result.warnings.map((w) => <Callout key={w} tone="warning">{w}</Callout>)}

              <CardSection title="What was extracted" subtitle="Correct anything that is wrong on My Profile">
                <dl className="grid gap-3 sm:grid-cols-2">
                  {[
                    ['Name', result.profile.full_name],
                    ['Headline', result.profile.headline],
                    ['Email', result.profile.email],
                    ['Phone', result.profile.phone],
                    ['Location', result.profile.location],
                    ['Total experience', `${result.profile.total_experience_years} years`],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded-lg bg-plane px-3 py-2">
                      <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">{label}</dt>
                      <dd className="mt-0.5 truncate text-sm font-medium text-ink">{value || '—'}</dd>
                    </div>
                  ))}
                </dl>

                <div className="mt-4">
                  <div className="label">Target roles</div>
                  <div className="flex flex-wrap gap-1.5">
                    {result.profile.target_roles.map((r) => (
                      <span key={r} className="chip border-brand-100 bg-brand-50 text-brand-700">{r}</span>
                    ))}
                  </div>
                </div>
                <div className="mt-4">
                  <div className="label">Skills ({result.profile.skills.length})</div>
                  <div className="flex flex-wrap gap-1.5">
                    {result.profile.skills.map((s) => <span key={s} className="chip">{s}</span>)}
                  </div>
                </div>
              </CardSection>
            </>
          )}
        </div>

        <div className="space-y-5">
          <CardSection title="Active resume">
            {active ? (
              <div className="space-y-3">
                <div className="flex items-start gap-3">
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-600">
                    <FileText className="h-5 w-5" />
                  </span>
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-ink">{active.filename}</div>
                    <div className="text-xs text-ink-muted">
                      {(active.size_bytes / 1024).toFixed(0)} KB · {formatDate(active.uploaded_at)}
                    </div>
                    <div className="mt-1 inline-flex items-center gap-1 text-xs text-state-goodInk">
                      <CheckCircle2 className="h-3.5 w-3.5" /> In use for all searches
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <a className="btn-ghost" href={api.resumeDownloadUrl(active.id)}>
                    <Download className="h-4 w-4" /> Download
                  </a>
                  <button className="btn-ghost" onClick={() => reparse.mutate(active.id)}
                          disabled={reparse.isPending}>
                    {reparse.isPending ? <Spinner /> : <RefreshCw className="h-4 w-4" />} Re-extract
                  </button>
                </div>
                <p className="text-xs text-ink-faint">
                  Re-extract after adding an AI key in Settings to get a sharper read of the same file.
                </p>
              </div>
            ) : (
              <p className="text-sm text-ink-muted">No resume uploaded yet.</p>
            )}
          </CardSection>

          {profile && (
            <CardSection title="Driving your searches">
              <ul className="space-y-2 text-sm">
                <li className="flex justify-between gap-3">
                  <span className="text-ink-muted">Target roles</span>
                  <span className="font-semibold text-ink">{profile.target_roles.length}</span>
                </li>
                <li className="flex justify-between gap-3">
                  <span className="text-ink-muted">Skills</span>
                  <span className="font-semibold text-ink">{profile.skills.length}</span>
                </li>
                <li className="flex justify-between gap-3">
                  <span className="text-ink-muted">Experience</span>
                  <span className="font-semibold text-ink">{profile.total_experience_years} yrs</span>
                </li>
                <li className="flex justify-between gap-3">
                  <span className="text-ink-muted">Preferred locations</span>
                  <span className="font-semibold text-ink">{profile.preferred_locations.length}</span>
                </li>
              </ul>
              <Link to="/profile" className="btn-ghost mt-4 w-full">Edit my profile</Link>
            </CardSection>
          )}

          {(resumes?.length ?? 0) > 1 && (
            <CardSection title="Previous uploads">
              <ul className="space-y-2">
                {resumes!.filter((r) => !r.is_active).map((r) => (
                  <li key={r.id} className="flex items-center justify-between gap-2 text-sm">
                    <div className="min-w-0">
                      <div className="truncate text-ink">{r.filename}</div>
                      <div className="text-xs text-ink-faint">{formatDate(r.uploaded_at)}</div>
                    </div>
                    <div className="flex shrink-0 gap-1">
                      <button className="btn-subtle px-2 py-1 text-xs"
                              onClick={() => activate.mutate(r.id)}>Use</button>
                      <button className="rounded p-1.5 text-ink-faint hover:text-state-critical"
                              onClick={() => remove.mutate(r.id)} aria-label="Delete">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </CardSection>
          )}
        </div>
      </div>
    </div>
  )
}
