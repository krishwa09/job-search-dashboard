export interface User { id: number; email: string; created_at: string }

export interface EducationItem {
  degree: string; field: string; institution: string
  start_year: string; end_year: string; score: string
}
export interface CertificationItem { name: string; issuer: string; year: string; credential_url?: string }
export interface ProjectItem { name: string; tech: string[]; description: string; url?: string }
export interface ExperienceItem {
  title: string; company: string; location: string
  start: string; end: string; is_current: boolean; bullets: string[]
}
export interface LanguageItem { name: string; proficiency: string }

export interface Profile {
  id: number
  full_name: string; headline: string; email: string; phone: string
  location: string; linkedin_url: string; github_url: string; summary: string
  total_experience_years: number
  skills: string[]; target_roles: string[]
  education: EducationItem[]; certifications: CertificationItem[]
  projects: ProjectItem[]; experience: ExperienceItem[]; languages: LanguageItem[]
  preferred_locations: string[]; open_to_remote: boolean
  expected_salary_min: number | null; expected_salary_max: number | null
  salary_currency: string; notice_period_days: number | null
  search_keywords: string[]; source_resume_id: number | null; updated_at: string
}

export interface Resume {
  id: number; filename: string; content_type: string; size_bytes: number
  parser: string; is_active: boolean; uploaded_at: string
}
export interface ResumeUploadResult {
  resume: Resume; profile: Profile; parser: string
  ai_used: boolean; warnings: string[]; text_preview: string
}

export interface Contact {
  id: number; job_id: number | null; kind: 'referral' | 'hr'
  full_name: string; designation: string; company: string; location: string
  linkedin_url: string; email: string; phone: string
  experience_years: number | null; relevance: string; relevance_score: number
  source: string; source_detail: string; verified: boolean
  outreach_status: string; outreach_notes: string
  contacted_at: string | null; created_at: string
}

export interface Application {
  id: number; job_id: number; status: string
  applied_at: string | null; follow_up_date: string | null
  notes: string; created_at: string; updated_at: string
}

export interface ApplicationEvent {
  id: number; from_status: string; to_status: string; note: string; created_at: string
}

export interface LinkedInSearchLink { label: string; description: string; url: string }

export interface Job {
  id: number
  source: string; source_label: string; external_id: string
  title: string; company: string; company_domain: string
  location: string; is_remote: boolean
  description: string; description_summary: string; skills: string[]
  salary_min: number | null; salary_max: number | null
  salary_currency: string; salary_text: string
  experience_min: number | null; experience_max: number | null; experience_text: string
  url: string; apply_url: string
  posted_at: string | null; source_updated_at: string | null; discovered_at: string
  duplicate_sources: { source: string; label: string; url: string }[]
  match_score: number | null; match_category: string
  match_breakdown: MatchBreakdown; match_rationale: string
  matched_skills: string[]; missing_skills: string[]; scored_at: string | null
  link_status: string; link_checked_at: string | null
  contacts_lookup_at: string | null; contacts_lookup_note: string
  is_hidden: boolean
  days_since_posted: number | null; is_new_today: boolean
  application: Application | null
  referral_contacts: Contact[]; hr_contacts: Contact[]
  linkedin_search_links: LinkedInSearchLink[]
}

export interface MatchComponent {
  score: number | null; weight: number; evaluated: boolean
  detail: Record<string, unknown> & { note?: string }
}
export interface MatchBreakdown {
  components?: Record<string, MatchComponent>
  deterministic_score?: number
  ai_score?: number
  strengths?: string[]
  gaps?: string[]
  jd_skills?: string[]
  adjacent_skills?: string[]
  experience_required?: string
  method?: string
}

export interface JobList { items: Job[]; total: number; page: number; page_size: number; pages: number }

export interface ProviderReportEntry {
  provider: string; label?: string; status: string; message: string
  fetched: number; added: number; duplicates?: number
}
export interface DiscoveryRun {
  id: number; trigger: string; status: string
  started_at: string; finished_at: string | null
  fetched: number; inserted: number; duplicates: number
  provider_report: ProviderReportEntry[]; error: string
}

export interface Dashboard {
  total_jobs: number; new_jobs_today: number; matching_jobs: number
  shortlisted: number; applications_submitted: number
  referral_contacts: number; hr_contacts: number; interviews_scheduled: number
  excellent: number; good: number; moderate: number; low: number
  status_counts: Record<string, number>
  source_counts: Record<string, number>
  recent_runs: DiscoveryRun[]
  profile_ready: boolean; ai_enabled: boolean; active_providers: number
  discovery_sources_note: string
  upcoming_followups: {
    application_id: number; job_id: number; title: string; company: string
    status: string; follow_up_date: string; days_away: number
  }[]
  applications_over_time: { date: string; count: number }[]
}

export interface ProviderStatus {
  key: string; label: string; configured: boolean; enabled: boolean
  requires_credentials: boolean; credential_keys: string[]
  missing_credentials: string[]; docs_url: string; region_note: string; access_note: string
}

export interface AppSettings {
  values: Record<string, string>
  secrets_set: Record<string, boolean>
  providers: ProviderStatus[]
  enrichment: Record<string, boolean>
  ai_enabled: boolean; discovery_enabled: boolean
  discovery_time: string; database: string
}

export interface StatusOption { value: string; label: string; is_applied: boolean }

export interface JobContactsResponse {
  referral_contacts: Contact[]
  hr_contacts: Contact[]
  linkedin_search_links: LinkedInSearchLink[]
  lookup_note: string
  lookup_at: string | null
  enrichment: Record<string, boolean>
  added?: number
  note?: string
}

export interface BulkImportItem {
  status: 'imported' | 'duplicate' | 'failed'
  job_id: number | null
  title: string
  company: string
  location: string
  source_label: string
  match_score: number | null
  match_category: string
  message: string
}

export interface BulkImportResult {
  total: number
  imported: number
  duplicates: number
  failed: number
  items: BulkImportItem[]
}
