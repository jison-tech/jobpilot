import type {
  ApplicationDraft,
  CompanySource,
  DiscoveryRun,
  FormFieldEntry,
  Job,
  JobStats,
  JobStatus,
  MasterProfileData,
  ResumeVariant,
  SyncStatus,
} from '../types';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: init?.body instanceof FormData ? undefined : { 'Content-Type': 'application/json' },
    ...init,
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch {
      // keep fallback message
    }
    throw new Error(message);
  }
  return res.json();
}

export const api = {
  getStats: () => request<JobStats>('/api/jobs/stats'),
  listJobs: (params: { status?: string; search?: string; city?: string; role?: string; min_score?: number }) => {
    const sp = new URLSearchParams();
    if (params.status) sp.set('status', params.status);
    if (params.search) sp.set('search', params.search);
    if (params.city && params.city !== 'all') sp.set('city', params.city);
    if (params.role && params.role !== 'all') sp.set('role', params.role);
    if (params.min_score && params.min_score > 0) sp.set('min_score', String(params.min_score));
    return request<{ total: number; items: Job[] }>(`/api/jobs?${sp.toString()}`);
  },
  getJob: (id: number) => request<Job>(`/api/jobs/${id}`),
  importUrl: (payload: { url: string; title?: string; company?: string; location?: string; jd_text?: string }) =>
    request<{ ok: boolean; duplicate: boolean; message?: string; job?: Job }>('/api/jobs/import-url', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  analyzeJob: (id: number) => request<Job>(`/api/jobs/${id}/analyze`, { method: 'POST' }),
  updateJobStatus: (id: number, status: JobStatus, notes?: string) =>
    request<Job>(`/api/jobs/${id}/status`, { method: 'PATCH', body: JSON.stringify({ status, notes }) }),
  updateNotes: (id: number, notes: string) =>
    request<{ ok: boolean; notes: string }>(`/api/jobs/${id}/notes`, {
      method: 'PATCH',
      body: JSON.stringify({ notes }),
    }),
  deleteJob: (id: number) => request<{ ok: boolean }>(`/api/jobs/${id}`, { method: 'DELETE' }),

  getProfile: () =>
    request<{
      exists: boolean;
      version?: number;
      profile: MasterProfileData;
      source_filename?: string;
      is_verified_by_user: boolean;
      updated_at?: string;
    }>('/api/profile'),
  saveProfile: (profile: MasterProfileData, is_verified_by_user: boolean) =>
    request('/api/profile', {
      method: 'PUT',
      body: JSON.stringify({ profile, is_verified_by_user }),
    }),
  uploadResume: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/api/profile/upload-resume', { method: 'POST', body: fd });
  },

  listJobResumes: (jobId: number) => request<{ items: ResumeVariant[] }>(`/api/resumes/job/${jobId}`),
  generateResume: (jobId: number, useProModel = false) =>
    request<ResumeVariant>(`/api/resumes/job/${jobId}/generate`, {
      method: 'POST',
      body: JSON.stringify({ use_pro_model: useProModel }),
    }),

  listDrafts: (status?: string) =>
    request<{ items: ApplicationDraft[] }>(`/api/applications/drafts${status ? `?status=${status}` : ''}`),
  prepareApplication: (jobId: number, resumeVariantId?: number) =>
    request<ApplicationDraft>('/api/applications/prepare', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId, resume_variant_id: resumeVariantId }),
    }),
  approveAndSubmit: (draftId: number, fields: FormFieldEntry[]) =>
    request<{ result: { status: string; error: string }; draft: ApplicationDraft }>(
      `/api/applications/drafts/${draftId}/approve-and-submit`,
      { method: 'POST', body: JSON.stringify({ confirm_approval: true, fields }) },
    ),
  openBrowser: (draftId: number) =>
    request<{ ok: boolean; reopened?: boolean }>(`/api/applications/drafts/${draftId}/open-browser`, { method: 'POST' }),
  discardDraft: (draftId: number) =>
    request<{ ok: boolean }>(`/api/applications/drafts/${draftId}/discard`, { method: 'POST' }),

  listSources: () => request<{ items: CompanySource[] }>('/api/sources'),
  createSource: (payload: { company_name: string; ats_type: string; board_slug: string; careers_url?: string }) =>
    request<CompanySource>('/api/sources', { method: 'POST', body: JSON.stringify(payload) }),
  toggleSource: (id: number, enabled: boolean) =>
    request<CompanySource>(`/api/sources/${id}`, { method: 'PATCH', body: JSON.stringify({ enabled }) }),
  deleteSource: (id: number) => request<{ ok: boolean }>(`/api/sources/${id}`, { method: 'DELETE' }),
  testSource: (id: number) =>
    request<{ ok: boolean; count?: number; sample?: string[]; error?: string }>(`/api/sources/${id}/test`, {
      method: 'POST',
    }),
  runDiscovery: (includeRemotive = true, includeEmailAlerts = false) =>
    request<DiscoveryRun>('/api/sources/discover', {
      method: 'POST',
      body: JSON.stringify({ include_remotive: includeRemotive, include_email_alerts: includeEmailAlerts }),
    }),
  listRuns: () => request<{ items: DiscoveryRun[] }>('/api/sources/runs'),

  getSyncStatus: () => request<SyncStatus>('/api/sync/status'),
  flushSync: () => request<{ ok: boolean; synced: number; failed: number; message: string }>('/api/sync/flush', { method: 'POST' }),
  pushAllSync: () => request<{ ok: boolean; synced: number; failed: number; message: string }>('/api/sync/push-all', { method: 'POST' }),
  testSync: () => request<{ ok: boolean; message: string }>('/api/sync/test', { method: 'POST' }),

  getAutopilotStatus: () =>
    request<{
      running: boolean;
      schedule_enabled: boolean;
      interval_hours: number;
      auto_prepare_forms: boolean;
      last_finished_at: string | null;
      next_run_at: string | null;
      last_summary: Record<string, unknown>;
      last_error: string;
    }>('/api/autopilot/status'),
  runAutopilot: (autoPrepareForms = false) =>
    request<{ ok: boolean; error?: string; summary?: Record<string, unknown> }>('/api/autopilot/run', {
      method: 'POST',
      body: JSON.stringify({ auto_prepare_forms: autoPrepareForms }),
    }),
  updateAutopilotSchedule: (payload: {
    schedule_enabled: boolean;
    interval_hours: number;
    auto_prepare_forms: boolean;
  }) =>
    request('/api/autopilot/schedule', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getSettings: () =>
    request<{
      values: Record<string, unknown>;
      gemini_configured: boolean;
      sheet_backend: string;
      sheet_webhook_configured: boolean;
      imap_configured: boolean;
      playwright_headless: boolean;
    }>('/api/settings'),
  updateSettings: (values: Record<string, unknown>) =>
    request('/api/settings', { method: 'PATCH', body: JSON.stringify({ values }) }),
  testGemini: () => request<{ ok: boolean; model?: string; reply?: string; error?: string }>('/api/settings/test-gemini', { method: 'POST' }),
};
