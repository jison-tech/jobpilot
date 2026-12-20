export type JobStatus =
  | 'discovered'
  | 'shortlisted'
  | 'applying'
  | 'applied'
  | 'rejected'
  | 'interview'
  | 'archived';

export interface JobAnalysis {
  match_score?: number;
  role_category?: string;
  eligibility_status?: 'eligible' | 'borderline' | 'ineligible';
  eligibility_reason?: string;
  matched_skills?: string[];
  missing_skills?: string[];
  experience_gap?: string;
  red_flags?: string[];
  recommended_action?: string;
  summary?: string;
}

export interface Job {
  id: number;
  canonical_url: string;
  apply_url: string;
  ats_type: string;
  policy_mode: 'api_supported' | 'form_fill_allowed' | 'manual_only';
  title: string;
  company: string;
  location: string;
  work_mode: string;
  source_name: string;
  department: string;
  role_category: string;
  eligibility_status: string;
  eligibility_notes: string;
  match_score: number | null;
  analysis: JobAnalysis;
  status: JobStatus;
  notes: string;
  discovered_at: string | null;
  applied_at: string | null;
  jd_raw?: string;
  latest_resume?: {
    id: number;
    pdf_filename: string;
    pdf_url: string;
    is_grounded_ok: boolean;
    warnings_count: number;
    created_at: string | null;
  } | null;
  latest_draft?: {
    id: number;
    status: string;
  } | null;
  history?: Array<{
    from_status: string;
    to_status: string;
    reason: string;
    created_at: string | null;
  }>;
}

export interface JobStats {
  discovered: number;
  shortlisted: number;
  applying: number;
  applied: number;
  rejected: number;
  interview: number;
  archived: number;
  total: number;
  awaiting_approval: number;
}

export interface ResumeVariant {
  id: number;
  job_id: number;
  pdf_filename: string;
  pdf_url: string;
  is_grounded_ok: boolean;
  warnings: Array<{ type: string; section: string; value: string; message: string }>;
  diff: {
    original_headline?: string;
    tailored_headline?: string;
    original_summary?: string;
    tailored_summary?: string;
    tailoring_rationale?: string;
    experience?: Array<{ id: string; label: string; original_bullets: string[]; tailored_bullets: string[] }>;
    projects?: Array<{ id: string; label: string; original_bullets: string[]; tailored_bullets: string[] }>;
  };
  created_at: string | null;
}

export interface FormFieldEntry {
  field_id: string;
  label: string;
  selector: string;
  field_type: string;
  value: string;
  confidence: number;
  is_uncertain: boolean;
  note: string;
}

export interface ApplicationDraft {
  id: number;
  job_id: number;
  job_title: string;
  company: string;
  location: string;
  match_score: number | null;
  status: string;
  form_url: string;
  ats_type: string;
  fields: FormFieldEntry[];
  uncertain_fields: FormFieldEntry[];
  screenshot_url: string;
  confirmation_screenshot_url: string;
  resume_variant: {
    id: number;
    pdf_filename: string;
    pdf_url: string;
    is_grounded_ok: boolean;
  } | null;
  error_message: string;
  approved_at: string | null;
  submitted_at: string | null;
  expires_at: string | null;
  created_at: string | null;
}

export interface MasterProfileData {
  contact: {
    full_name: string;
    email: string;
    phone: string;
    location: string;
    linkedin_url: string;
    github_url: string;
    portfolio_url: string;
  };
  headline: string;
  summary: string;
  education: Array<{
    id: string;
    degree: string;
    branch: string;
    institution: string;
    location: string;
    start_year: string;
    grad_year: string;
    cgpa_or_score: string;
  }>;
  skills: Record<string, string[]>;
  projects: Array<{
    id: string;
    title: string;
    tech_stack: string[];
    dates: string;
    link: string;
    bullets: string[];
  }>;
  experience: Array<{
    id: string;
    role: string;
    company: string;
    location: string;
    dates: string;
    bullets: string[];
  }>;
  certifications: string[];
  achievements: string[];
  common_answers: {
    work_authorization: string;
    requires_sponsorship: boolean;
    willing_to_relocate: boolean;
    preferred_locations: string;
    notice_period: string;
    expected_ctc: string;
    current_ctc: string;
    gender: string;
    availability: string;
  };
}

export interface CompanySource {
  id: number;
  company_name: string;
  ats_type: string;
  board_slug: string;
  careers_url: string;
  enabled: boolean;
  last_synced_at: string | null;
  last_job_count: number;
  last_error: string;
}

export interface DiscoveryRun {
  id: number;
  started_at: string | null;
  finished_at: string | null;
  sources_checked: number;
  raw_found: number;
  duplicates_skipped: number;
  filtered_out: number;
  new_saved: number;
  errors: string[];
}

export interface SyncStatus {
  backend: string;
  configured: boolean;
  pending: number;
  failed: number;
  synced: number;
  last_synced_at: string | null;
  last_error: string;
}
