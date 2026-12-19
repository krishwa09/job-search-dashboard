import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Plus, Save, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import type {
  CertificationItem, EducationItem, ExperienceItem, Profile, ProjectItem,
} from '../api/types'
import { CardSection } from '../components/charts'
import { Callout, PageHeader, Spinner, TagInput, Toggle } from '../components/ui'

const SKILL_SUGGESTIONS = [
  'Java', 'Python', 'JavaScript', 'TypeScript', 'SQL', 'Selenium', 'Playwright',
  'Cypress', 'TestNG', 'JUnit', 'PyTest', 'REST Assured', 'Postman', 'JMeter',
  'Jenkins', 'GitHub Actions', 'Docker', 'Kubernetes', 'Maven', 'Gradle', 'Git',
  'AWS', 'Azure', 'GCP', 'React', 'Spring Boot', 'MySQL', 'PostgreSQL', 'MongoDB',
  'Cucumber', 'Appium', 'Agile', 'Scrum', 'JIRA', 'Allure', 'API Testing',
]

export default function MyProfile() {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: ['profile'], queryFn: api.profile })
  const [form, setForm] = useState<Profile | null>(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => { if (data) setForm(data) }, [data])

  const save = useMutation({
    mutationFn: (patch: Partial<Profile>) => api.updateProfile(patch),
    onSuccess: (next) => {
      setForm(next)
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
      qc.invalidateQueries({ queryKey: ['profile'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const rescore = useMutation({
    mutationFn: () => api.rescoreAll(false),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  if (isLoading || !form) {
    return <div className="flex items-center gap-2 text-sm text-ink-muted"><Spinner /> Loading profile…</div>
  }

  const set = <K extends keyof Profile>(key: K, value: Profile[K]) =>
    setForm((f) => (f ? { ...f, [key]: value } : f))

  const submit = () => {
    const {
      id: _id, updated_at: _u, source_resume_id: _s, ...patch
    } = form
    save.mutate(patch)
  }

  return (
    <div>
      <PageHeader
        title="My Profile"
        subtitle="Everything extracted from your resume, fully editable. This is what drives job discovery and match scoring."
        actions={
          <>
            <button className="btn-ghost" onClick={() => rescore.mutate()} disabled={rescore.isPending}>
              {rescore.isPending ? <Spinner /> : <Sparkles className="h-4 w-4" />} Re-score all jobs
            </button>
            <button className="btn-primary" onClick={submit} disabled={save.isPending}>
              {save.isPending ? <Spinner /> : <Save className="h-4 w-4" />} Save changes
            </button>
          </>
        }
      />

      {saved && (
        <div className="mb-5">
          <Callout tone="good">
            Profile saved. Use <strong>Re-score all jobs</strong> to apply the change to jobs you
            have already discovered.
          </Callout>
        </div>
      )}
      {save.isError && (
        <div className="mb-5"><Callout tone="critical">{(save.error as Error).message}</Callout></div>
      )}
      {!form.target_roles.length && (
        <div className="mb-5">
          <Callout tone="warning" title="Add at least one target role">
            Job discovery searches by target role. Add one below, or upload a resume on{' '}
            <Link to="/resume" className="link font-semibold">My Resume</Link>.
          </Callout>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <CardSection title="Who you are">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="label">Full name</label>
                <input className="input" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} />
              </div>
              <div>
                <label className="label">Headline</label>
                <input className="input" value={form.headline} onChange={(e) => set('headline', e.target.value)} />
              </div>
              <div>
                <label className="label">Email</label>
                <input className="input" type="email" value={form.email} onChange={(e) => set('email', e.target.value)} />
              </div>
              <div>
                <label className="label">Phone</label>
                <input className="input" value={form.phone} onChange={(e) => set('phone', e.target.value)} />
              </div>
              <div>
                <label className="label">Current location</label>
                <input className="input" value={form.location} onChange={(e) => set('location', e.target.value)} />
              </div>
              <div>
                <label className="label">LinkedIn URL</label>
                <input className="input" value={form.linkedin_url} onChange={(e) => set('linkedin_url', e.target.value)} />
              </div>
            </div>
            <div className="mt-3">
              <label className="label">Professional summary</label>
              <textarea className="input min-h-[90px]" value={form.summary}
                        onChange={(e) => set('summary', e.target.value)} />
            </div>
          </CardSection>

          <CardSection title="Target roles" subtitle="Discovery searches each of these on every portal">
            <TagInput values={form.target_roles} onChange={(v) => set('target_roles', v)}
                      placeholder="e.g. SDET, QA Automation Engineer" />
            <div className="mt-4">
              <label className="label">Extra search keywords (optional)</label>
              <TagInput values={form.search_keywords} onChange={(v) => set('search_keywords', v)}
                        placeholder="e.g. Playwright automation, test architect" />
            </div>
          </CardSection>

          <CardSection title={`Technical skills (${form.skills.length})`}
                       subtitle="Match scores compare these against the full job description">
            <TagInput values={form.skills} onChange={(v) => set('skills', v)}
                      placeholder="Type a skill and press Enter" suggestions={SKILL_SUGGESTIONS} />
          </CardSection>

          <CardSection
            title="Work experience"
            action={
              <button className="btn-subtle"
                      onClick={() => set('experience', [...form.experience, {
                        title: '', company: '', location: '', start: '', end: '',
                        is_current: false, bullets: [],
                      } as ExperienceItem])}>
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            }
          >
            <div className="space-y-3">
              {form.experience.map((item, index) => (
                <div key={index} className="rounded-xl2 border border-hair p-3">
                  <div className="grid gap-2 sm:grid-cols-2">
                    <input className="input" placeholder="Job title" value={item.title}
                           onChange={(e) => {
                             const next = [...form.experience]
                             next[index] = { ...item, title: e.target.value }
                             set('experience', next)
                           }} />
                    <input className="input" placeholder="Company" value={item.company}
                           onChange={(e) => {
                             const next = [...form.experience]
                             next[index] = { ...item, company: e.target.value }
                             set('experience', next)
                           }} />
                    <input className="input" placeholder="Start (YYYY-MM)" value={item.start}
                           onChange={(e) => {
                             const next = [...form.experience]
                             next[index] = { ...item, start: e.target.value }
                             set('experience', next)
                           }} />
                    <input className="input" placeholder={item.is_current ? 'Present' : 'End (YYYY-MM)'}
                           value={item.end}
                           onChange={(e) => {
                             const next = [...form.experience]
                             next[index] = { ...item, end: e.target.value }
                             set('experience', next)
                           }} />
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <Toggle checked={item.is_current} label="Current role"
                            onChange={(v) => {
                              const next = [...form.experience]
                              next[index] = { ...item, is_current: v }
                              set('experience', next)
                            }} />
                    <button className="rounded p-1.5 text-ink-faint hover:text-state-critical"
                            onClick={() => set('experience', form.experience.filter((_, i) => i !== index))}
                            aria-label="Remove experience">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
              {!form.experience.length && <p className="text-sm text-ink-muted">No work experience recorded.</p>}
            </div>
          </CardSection>

          <CardSection
            title="Education"
            action={
              <button className="btn-subtle"
                      onClick={() => set('education', [...form.education, {
                        degree: '', field: '', institution: '', start_year: '', end_year: '', score: '',
                      } as EducationItem])}>
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            }
          >
            <div className="space-y-3">
              {form.education.map((item, index) => (
                <div key={index} className="grid gap-2 rounded-xl2 border border-hair p-3 sm:grid-cols-6">
                  {(['degree', 'field', 'institution'] as const).map((field) => (
                    <input key={field} className="input sm:col-span-2" placeholder={field}
                           value={item[field]}
                           onChange={(e) => {
                             const next = [...form.education]
                             next[index] = { ...item, [field]: e.target.value }
                             set('education', next)
                           }} />
                  ))}
                  <input className="input sm:col-span-2" placeholder="End year" value={item.end_year}
                         onChange={(e) => {
                           const next = [...form.education]
                           next[index] = { ...item, end_year: e.target.value }
                           set('education', next)
                         }} />
                  <input className="input sm:col-span-3" placeholder="Score / CGPA" value={item.score}
                         onChange={(e) => {
                           const next = [...form.education]
                           next[index] = { ...item, score: e.target.value }
                           set('education', next)
                         }} />
                  <button className="btn-ghost sm:col-span-1"
                          onClick={() => set('education', form.education.filter((_, i) => i !== index))}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              {!form.education.length && <p className="text-sm text-ink-muted">No education recorded.</p>}
            </div>
          </CardSection>

          <CardSection
            title="Certifications"
            action={
              <button className="btn-subtle"
                      onClick={() => set('certifications', [...form.certifications, {
                        name: '', issuer: '', year: '',
                      } as CertificationItem])}>
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            }
          >
            <div className="space-y-2">
              {form.certifications.map((item, index) => (
                <div key={index} className="grid gap-2 sm:grid-cols-7">
                  <input className="input sm:col-span-3" placeholder="Certification name" value={item.name}
                         onChange={(e) => {
                           const next = [...form.certifications]
                           next[index] = { ...item, name: e.target.value }
                           set('certifications', next)
                         }} />
                  <input className="input sm:col-span-2" placeholder="Issuer" value={item.issuer}
                         onChange={(e) => {
                           const next = [...form.certifications]
                           next[index] = { ...item, issuer: e.target.value }
                           set('certifications', next)
                         }} />
                  <input className="input sm:col-span-1" placeholder="Year" value={item.year}
                         onChange={(e) => {
                           const next = [...form.certifications]
                           next[index] = { ...item, year: e.target.value }
                           set('certifications', next)
                         }} />
                  <button className="btn-ghost sm:col-span-1"
                          onClick={() => set('certifications', form.certifications.filter((_, i) => i !== index))}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              {!form.certifications.length && (
                <p className="text-sm text-ink-muted">No certifications yet. Add one above.</p>
              )}
            </div>
          </CardSection>

          <CardSection
            title="Projects"
            action={
              <button className="btn-subtle"
                      onClick={() => set('projects', [...form.projects, {
                        name: '', tech: [], description: '',
                      } as ProjectItem])}>
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            }
          >
            <div className="space-y-3">
              {form.projects.map((item, index) => (
                <div key={index} className="rounded-xl2 border border-hair p-3">
                  <div className="flex gap-2">
                    <input className="input" placeholder="Project name" value={item.name}
                           onChange={(e) => {
                             const next = [...form.projects]
                             next[index] = { ...item, name: e.target.value }
                             set('projects', next)
                           }} />
                    <button className="rounded p-1.5 text-ink-faint hover:text-state-critical"
                            onClick={() => set('projects', form.projects.filter((_, i) => i !== index))}
                            aria-label="Remove project">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="mt-2">
                    <TagInput values={item.tech}
                              onChange={(v) => {
                                const next = [...form.projects]
                                next[index] = { ...item, tech: v }
                                set('projects', next)
                              }}
                              placeholder="Technologies used" suggestions={SKILL_SUGGESTIONS} />
                  </div>
                  <textarea className="input mt-2 min-h-[64px]" placeholder="What it does"
                            value={item.description}
                            onChange={(e) => {
                              const next = [...form.projects]
                              next[index] = { ...item, description: e.target.value }
                              set('projects', next)
                            }} />
                </div>
              ))}
              {!form.projects.length && <p className="text-sm text-ink-muted">No projects recorded.</p>}
            </div>
          </CardSection>
        </div>

        <div className="space-y-5">
          <CardSection title="Experience & availability">
            <div>
              <label className="label">Total professional experience (years)</label>
              <input className="input" type="number" min={0} max={60} step={0.5}
                     value={form.total_experience_years}
                     onChange={(e) => set('total_experience_years', Number(e.target.value))} />
            </div>
            <div className="mt-3">
              <label className="label">Notice period (days)</label>
              <input className="input" type="number" min={0} max={365}
                     value={form.notice_period_days ?? ''}
                     onChange={(e) => set('notice_period_days', e.target.value ? Number(e.target.value) : null)} />
            </div>
          </CardSection>

          <CardSection title="Where you want to work">
            <label className="label">Preferred locations</label>
            <TagInput values={form.preferred_locations} onChange={(v) => set('preferred_locations', v)}
                      placeholder="e.g. Gurgaon, Bengaluru, Remote" />
            <div className="mt-3">
              <Toggle checked={form.open_to_remote} label="Open to fully remote roles"
                      onChange={(v) => set('open_to_remote', v)} />
            </div>
          </CardSection>

          <CardSection title="Expected salary" subtitle="Annual, in your currency">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="label">Minimum</label>
                <input className="input" type="number" min={0} step={50000}
                       value={form.expected_salary_min ?? ''}
                       onChange={(e) => set('expected_salary_min', e.target.value ? Number(e.target.value) : null)} />
              </div>
              <div>
                <label className="label">Maximum</label>
                <input className="input" type="number" min={0} step={50000}
                       value={form.expected_salary_max ?? ''}
                       onChange={(e) => set('expected_salary_max', e.target.value ? Number(e.target.value) : null)} />
              </div>
            </div>
            <div className="mt-3">
              <label className="label">Currency</label>
              <select className="input" value={form.salary_currency}
                      onChange={(e) => set('salary_currency', e.target.value)}>
                {['INR', 'USD', 'EUR', 'GBP', 'AED', 'SGD'].map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <p className="mt-2 text-xs text-ink-faint">
              ₹15,00,000 is entered as 1500000.
            </p>
          </CardSection>

          <button className="btn-primary w-full" onClick={submit} disabled={save.isPending}>
            {save.isPending ? <Spinner /> : <Save className="h-4 w-4" />} Save changes
          </button>
        </div>
      </div>
    </div>
  )
}
