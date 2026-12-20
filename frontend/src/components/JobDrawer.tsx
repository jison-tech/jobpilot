import React, { useEffect, useState } from 'react';
import {
  X,
  ExternalLink,
  Sparkles,
  FileText,
  Send,
  Trash2,
  Loader2,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';
import { api } from '../api/client';
import type { Job, JobStatus, ResumeVariant } from '../types';
import { PolicyBadge, StatusBadge } from './StatusBadge';
import { ResumeDiffViewer } from './ResumeDiffViewer';

interface JobDrawerProps {
  jobId: number | null;
  onClose: () => void;
  onChanged: () => void;
  onOpenApprovalQueue: () => void;
}

const STATUSES: JobStatus[] = ['discovered', 'shortlisted', 'applying', 'applied', 'interview', 'rejected', 'archived'];

export const JobDrawer: React.FC<JobDrawerProps> = ({ jobId, onClose, onChanged, onOpenApprovalQueue }) => {
  const [job, setJob] = useState<Job | null>(null);
  const [resumes, setResumes] = useState<ResumeVariant[]>([]);
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState<string>('');
  const [message, setMessage] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [usePro, setUsePro] = useState(false);

  const load = async (id: number) => {
    const [j, r] = await Promise.all([api.getJob(id), api.listJobResumes(id)]);
    setJob(j);
    setNotes(j.notes || '');
    setResumes(r.items);
  };

  useEffect(() => {
    if (!jobId) {
      setJob(null);
      return;
    }
    setMessage(null);
    load(jobId).catch((e) => setMessage({ type: 'err', text: String(e) }));
  }, [jobId]);

  if (!jobId || !job) return null;

  const runAction = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    setMessage(null);
    try {
      await fn();
    } catch (err) {
      setMessage({ type: 'err', text: err instanceof Error ? err.message : 'Action failed' });
    } finally {
      setBusy('');
    }
  };

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/30">
      <div className="flex h-full w-full max-w-3xl flex-col bg-white shadow-2xl border-l border-slate-200">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div className="space-y-1 pr-4">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">{job.title}</h2>
              <StatusBadge status={job.status} />
              <PolicyBadge mode={job.policy_mode} />
            </div>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600">
              <span className="font-medium text-slate-800">{job.company}</span>
              <span>• {job.location || 'Location unspecified'}</span>
              {job.role_category && <span>• {job.role_category}</span>}
              <a
                href={job.canonical_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
              >
                Open Listing <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Scrollable body */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-6">
          {message && (
            <div
              className={`flex items-start gap-2 rounded-lg border p-3 text-xs ${
                message.type === 'ok'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                  : 'bg-rose-50 border-rose-200 text-rose-800'
              }`}
            >
              {message.type === 'ok' ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <AlertCircle className="h-4 w-4 shrink-0" />}
              <span>{message.text}</span>
            </div>
          )}

          {/* Action Bar */}
          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-50 p-3 border border-slate-200">
            <select
              value={job.status}
              onChange={(e) =>
                runAction('status', async () => {
                  await api.updateJobStatus(job.id, e.target.value as JobStatus);
                  await load(job.id);
                  onChanged();
                  setMessage({ type: 'ok', text: `Status updated to ${e.target.value}. Queued for Google Sheets sync.` });
                })
              }
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:outline-none"
            >
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s.charAt(0).toUpperCase() + s.slice(1)}
                </option>
              ))}
            </select>

            <button
              disabled={!!busy}
              onClick={() =>
                runAction('analyze', async () => {
                  await api.analyzeJob(job.id);
                  await load(job.id);
                  onChanged();
                  setMessage({ type: 'ok', text: 'Gemini JD analysis completed.' });
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy === 'analyze' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              Analyze JD
            </button>

            <button
              disabled={!!busy}
              onClick={() =>
                runAction('resume', async () => {
                  await api.generateResume(job.id, usePro);
                  await load(job.id);
                  onChanged();
                  setMessage({ type: 'ok', text: 'Tailored resume PDF generated and fact-checked.' });
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {busy === 'resume' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />}
              Tailor Resume
            </button>

            <label className="inline-flex items-center gap-1 text-xs text-slate-600 px-1">
              <input type="checkbox" checked={usePro} onChange={(e) => setUsePro(e.target.checked)} className="rounded" />
              Use Pro model
            </label>

            {job.policy_mode !== 'manual_only' && (
              <button
                disabled={!!busy}
                onClick={() =>
                  runAction('prepare', async () => {
                    const draft = await api.prepareApplication(job.id, resumes[0]?.id);
                    await load(job.id);
                    onChanged();
                    setMessage({
                      type: draft.status === 'awaiting_approval' ? 'ok' : 'err',
                      text:
                        draft.status === 'awaiting_approval'
                          ? 'Form filled and paused before Submit! Open Approval Queue to review and submit.'
                          : draft.error_message || 'Draft needs manual action in browser.',
                    });
                    if (draft.status === 'awaiting_approval' || draft.status === 'needs_manual_action') {
                      onOpenApprovalQueue();
                    }
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {busy === 'prepare' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                Fill Form (For Approval)
              </button>
            )}

            <button
              onClick={() =>
                runAction('delete', async () => {
                  await api.deleteJob(job.id);
                  onChanged();
                  onClose();
                })
              }
              className="ml-auto rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
              title="Delete job"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>

          {/* Match Analysis */}
          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Match & Eligibility Analysis</h3>
            <div className="rounded-xl border border-slate-200 p-4 space-y-3">
              <div className="flex flex-wrap items-center gap-4">
                <div className="rounded-lg bg-indigo-50 px-3.5 py-2 text-center border border-indigo-100">
                  <div className="text-2xl font-bold text-indigo-700">
                    {job.match_score != null ? `${Math.round(job.match_score)}%` : '—'}
                  </div>
                  <div className="text-[11px] font-medium text-indigo-600">Match Score</div>
                </div>
                <div className="flex-1 text-sm text-slate-700 space-y-1">
                  <div>
                    <span className="font-medium">Eligibility:</span>{' '}
                    <span className="capitalize">{job.eligibility_status}</span>
                    {job.eligibility_notes && <span className="text-slate-500"> — {job.eligibility_notes}</span>}
                  </div>
                  {job.analysis?.summary && <p className="text-xs text-slate-600">{job.analysis.summary}</p>}
                </div>
              </div>

              {(job.analysis?.matched_skills?.length || job.analysis?.missing_skills?.length) ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                  <div>
                    <div className="text-xs font-medium text-emerald-700 mb-1.5">Matched Skills</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(job.analysis.matched_skills || []).map((s) => (
                        <span key={s} className="rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] text-emerald-700">
                          {s}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-rose-700 mb-1.5">Missing / Gaps</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(job.analysis.missing_skills || []).map((s) => (
                        <span key={s} className="rounded bg-rose-50 border border-rose-200 px-2 py-0.5 text-[11px] text-rose-700">
                          {s}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              ) : null}

              {job.analysis?.red_flags?.length ? (
                <div className="rounded-lg bg-amber-50 border border-amber-200 p-2.5 text-xs text-amber-800">
                  <span className="font-semibold">Watch out: </span>
                  {job.analysis.red_flags.join(' • ')}
                </div>
              ) : null}
            </div>
          </section>

          {/* Tailored Resume */}
          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Tailored Resume & Fact-Check Diff</h3>
            {resumes.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
                No tailored resume generated yet. Click <strong>Tailor Resume</strong> above to create a grounded ATS-friendly PDF.
              </div>
            ) : (
              <ResumeDiffViewer variant={resumes[0]} />
            )}
          </section>

          {/* Notes */}
          <section className="space-y-2">
            <h3 className="text-sm font-semibold text-slate-900">Notes</h3>
            <div className="flex gap-2">
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Recruiter name, interview date, follow-up notes..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
              <button
                onClick={() =>
                  runAction('notes', async () => {
                    await api.updateNotes(job.id, notes);
                    setMessage({ type: 'ok', text: 'Notes saved and queued for Google Sheets sync.' });
                  })
                }
                className="self-end rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Save
              </button>
            </div>
          </section>

          {/* JD */}
          <section className="space-y-2">
            <h3 className="text-sm font-semibold text-slate-900">Job Description</h3>
            <pre className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs font-sans text-slate-700 leading-relaxed max-h-96 overflow-y-auto">
              {job.jd_raw || 'No job description stored yet.'}
            </pre>
          </section>
        </div>
      </div>
    </div>
  );
};
