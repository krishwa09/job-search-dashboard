import type {
  AppSettings, Contact, Dashboard, DiscoveryRun, Job, JobContactsResponse,
  JobList, Profile, Resume, ResumeUploadResult, StatusOption, User,
  ApplicationEvent,
  BulkImportResult,
} from './types'

const TOKEN_KEY = 'jobportal.token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}
export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
    this.name = 'ApiError'
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && !(init.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }

  let resp: Response
  try {
    resp = await fetch(path, { ...init, headers })
  } catch {
    throw new ApiError(0, 'Cannot reach the API. Is the backend running on port 8000?')
  }

  if (resp.status === 401) {
    setToken(null)
    if (!path.includes('/auth/')) window.location.href = '/login'
    throw new ApiError(401, 'Your session expired. Please sign in again.')
  }
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`
    try {
      const body = await resp.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (Array.isArray(body.detail)) {
        detail = body.detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join('; ')
      }
    } catch { /* keep default */ }
    throw new ApiError(resp.status, detail)
  }
  if (resp.status === 204) return undefined as T
  return resp.json() as Promise<T>
}

export type JobQuery = {
  page?: number; page_size?: number; sort?: string; search?: string
  company?: string; location?: string; source?: string; skills?: string[]
  min_score?: number; max_score?: number; category?: string
  posted_within_days?: number; min_experience?: number; max_experience?: number
  min_salary?: number; remote_only?: boolean; include_hidden?: boolean
  status?: string; applied?: boolean; shortlisted?: boolean; untracked?: boolean
}

function qs(params: Record<string, unknown>): string {
  const sp = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '' || value === false) continue
    if (Array.isArray(value)) value.forEach((v) => sp.append(key, String(v)))
    else sp.append(key, String(value))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const api = {
  // auth
  bootstrap: () => request<{ has_users: boolean; ai_enabled: boolean }>('/api/auth/bootstrap'),
  register: (email: string, password: string) =>
    request<{ access_token: string; user: User }>('/api/auth/register', {
      method: 'POST', body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>('/api/auth/login', {
      method: 'POST', body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>('/api/auth/me'),

  // resume
  resumes: () => request<Resume[]>('/api/resume'),
  activeResume: () => request<Resume | null>('/api/resume/active'),
  uploadResume: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<ResumeUploadResult>('/api/resume/upload', { method: 'POST', body: form })
  },
  reparseResume: (id: number) =>
    request<ResumeUploadResult>(`/api/resume/${id}/reparse`, { method: 'POST' }),
  activateResume: (id: number) =>
    request<Resume>(`/api/resume/${id}/activate`, { method: 'POST' }),
  deleteResume: (id: number) => request<void>(`/api/resume/${id}`, { method: 'DELETE' }),
  resumeText: (id: number) =>
    request<{ id: number; filename: string; text: string; parsed: Record<string, unknown> }>(
      `/api/resume/${id}/text`),
  resumeDownloadUrl: (id: number) => `/api/resume/${id}/download`,

  // profile
  profile: () => request<Profile>('/api/profile'),
  updateProfile: (patch: Partial<Profile>) =>
    request<Profile>('/api/profile', { method: 'PUT', body: JSON.stringify(patch) }),

  // jobs
  jobs: (query: JobQuery = {}) => request<JobList>(`/api/jobs${qs(query)}`),
  job: (id: number) => request<Job>(`/api/jobs/${id}`),
  filterOptions: () => request<{
    companies: { value: string; count: number }[]
    locations: { value: string; count: number }[]
    sources: { value: string; label: string; count: number }[]
    skills: { value: string; count: number }[]
  }>('/api/jobs/filter-options'),
  discover: (body: {
    providers?: string[] | null; max_days_old?: number
    limit_per_provider?: number; score_with_ai?: boolean
  }) => request<DiscoveryRun>('/api/jobs/discover', { method: 'POST', body: JSON.stringify(body) }),
  discoveryRuns: () => request<DiscoveryRun[]>('/api/jobs/runs'),
  importBulk: (text: string) =>
    request<BulkImportResult>('/api/jobs/import-bulk', {
      method: 'POST', body: JSON.stringify({ text }),
    }),

  importJob: (body: {
    url: string; title: string; company: string; location?: string
    description?: string; source_label?: string; salary_text?: string
  }) => request<Job>('/api/jobs/import', { method: 'POST', body: JSON.stringify(body) }),
  patchJob: (id: number, patch: { is_hidden?: boolean; company_domain?: string }) =>
    request<Job>(`/api/jobs/${id}`, { method: 'PATCH', body: JSON.stringify(patch) }),
  deleteJob: (id: number) => request<void>(`/api/jobs/${id}`, { method: 'DELETE' }),
  rescoreJob: (id: number, useAi = true) =>
    request<Job>(`/api/jobs/${id}/rescore?use_ai=${useAi}`, { method: 'POST' }),
  rescoreAll: (useAi = false, limit?: number) =>
    request<{ rescored: number; used_ai: boolean }>(
      `/api/jobs/rescore-all${qs({ use_ai: useAi, limit })}`, { method: 'POST' }),
  checkLink: (id: number) => request<Job>(`/api/jobs/${id}/check-link`, { method: 'POST' }),

  // applications
  statuses: () => request<StatusOption[]>('/api/applications/statuses'),
  setStatus: (jobId: number, status: string, note = '') =>
    request<Job>(`/api/jobs/${jobId}/status`, {
      method: 'POST', body: JSON.stringify({ status, note }),
    }),
  markApplied: (jobId: number, applied: boolean) =>
    request<Job>(`/api/jobs/${jobId}/mark-applied`, {
      method: 'POST', body: JSON.stringify({ applied }),
    }),
  patchApplication: (id: number, patch: {
    status?: string; follow_up_date?: string | null; notes?: string
  }) => request<Job>(`/api/applications/${id}`, { method: 'PATCH', body: JSON.stringify(patch) }),
  applicationEvents: (id: number) =>
    request<ApplicationEvent[]>(`/api/applications/${id}/events`),

  // contacts
  contacts: (query: { kind?: string; company?: string; search?: string; job_id?: number } = {}) =>
    request<Contact[]>(`/api/contacts${qs(query)}`),
  jobContacts: (jobId: number) => request<JobContactsResponse>(`/api/jobs/${jobId}/contacts`),
  discoverContacts: (jobId: number) =>
    request<JobContactsResponse>(`/api/jobs/${jobId}/contacts/discover`, { method: 'POST' }),
  createContact: (body: Partial<Contact> & { job_id?: number | null; kind: string }) =>
    request<Contact>('/api/contacts', { method: 'POST', body: JSON.stringify(body) }),
  updateContact: (id: number, patch: Partial<Contact>) =>
    request<Contact>(`/api/contacts/${id}`, { method: 'PATCH', body: JSON.stringify(patch) }),
  deleteContact: (id: number) => request<void>(`/api/contacts/${id}`, { method: 'DELETE' }),

  // dashboard & settings
  dashboard: () => request<Dashboard>('/api/dashboard'),
  settings: () => request<AppSettings>('/api/settings'),
  updateSettings: (values: Record<string, string>) =>
    request<AppSettings>('/api/settings', { method: 'PUT', body: JSON.stringify({ values }) }),

  // export
  exportUrl: (kind: 'jobs' | 'applications' | 'contacts' | 'all', fmt: 'csv' | 'xlsx' = 'csv') =>
    kind === 'all' ? '/api/export/all' : `/api/export/${kind}?fmt=${fmt}`,
}

/** Exports need the auth header, so fetch as a blob and save it. */
export async function downloadExport(url: string, filename: string) {
  const headers = new Headers()
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const resp = await fetch(url, { headers })
  if (!resp.ok) throw new ApiError(resp.status, `Export failed (${resp.status})`)
  const blob = await resp.blob()
  const href = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(href)
}
