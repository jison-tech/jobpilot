import React, { useEffect, useState } from 'react';
import {
  ShieldCheck,
  CheckCircle2,
  ExternalLink,
  Trash2,
  AlertTriangle,
  FileDown,
  Loader2,
} from 'lucide-react';
import { api } from '../api/client';
import type { ApplicationDraft, FormFieldEntry } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const ApprovalQueuePage: React.FC<{ onChanged: () => void }> = ({ onChanged }) => {
  const [drafts, setDrafts] = useState<ApplicationDraft[]>([]);
  const [editedFields, setEditedFields] = useState<Record<number, FormFieldEntry[]>>({});
  const [confirmed, setConfirmed] = useState<Record<number, boolean>>({});
  const [busyId, setBusyId] = useState<number | null>(null);
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = async () => {
    const res = await api.listDrafts();
    setDrafts(res.items);
    const map: Record<number, FormFieldEntry[]> = {};
    for (const d of res.items) map[d.id] = d.fields;
    setEditedFields(map);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const updateField = (draftId: number, idx: number, value: string) => {
    setEditedFields((prev) => {
      const copy = [...(prev[draftId] || [])];
      copy[idx] = { ...copy[idx], value };
      return { ...prev, [draftId]: copy };
    });
  };

  const pending = drafts.filter((d) => ['awaiting_approval', 'needs_manual_action'].includes(d.status));
  const history = drafts.filter((d) => !['awaiting_approval', 'needs_manual_action'].includes(d.status));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Approval Queue</h1>
        <p className="text-sm text-slate-500">
          Every application pauses here BEFORE Submit. Inspect the screenshot, verify every field, and approve explicitly.
        </p>
      </div>

      {banner && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            banner.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-rose-50 border-rose-200 text-rose-800'
          }`}
        >
          {banner.text}
        </div>
      )}

      {pending.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <ShieldCheck className="mx-auto h-10 w-10 text-emerald-500 mb-3" />
          <div className="text-sm font-semibold text-slate-800">No applications awaiting approval</div>
          <p className="mt-1 text-xs text-slate-500">
            Open a shortlisted job in the Pipeline and click <strong>Fill Form (For Approval)</strong> to queue it here.
          </p>
        </div>
      ) : (
        pending.map((draft) => {
          const fields = editedFields[draft.id] || [];
          const isChecked = !!confirmed[draft.id];
          return (
            <div key={draft.id} className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-5 py-3.5">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-base font-semibold text-slate-900">
                      {draft.job_title} — {draft.company}
                    </h2>
                    <StatusBadge status={draft.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {draft.location} • ATS: {draft.ats_type} • Draft #{draft.id}
                  </div>
                </div>
                {draft.resume_variant?.pdf_url && (
                  <a
                    href={draft.resume_variant.pdf_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    Attached PDF
                  </a>
                )}
              </div>

              {draft.error_message && (
                <div className="flex items-start gap-2 bg-orange-50 border-b border-orange-200 px-5 py-3 text-xs text-orange-800">
                  <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{draft.error_message}</span>
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-slate-200">
                {/* Screenshot */}
                <div className="p-5 space-y-2 bg-slate-50/50">
                  <div className="text-xs font-semibold text-slate-700 uppercase tracking-wide">
                    Pre-Submit Form Screenshot
                  </div>
                  {draft.screenshot_url ? (
                    <a href={draft.screenshot_url} target="_blank" rel="noreferrer">
                      <img
                        src={draft.screenshot_url}
                        alt="Application form preview"
                        className="w-full rounded-lg border border-slate-200 shadow-sm max-h-[500px] object-cover object-top"
                      />
                    </a>
                  ) : (
                    <div className="rounded-lg border border-dashed border-slate-300 p-10 text-center text-xs text-slate-400">
                      No screenshot captured
                    </div>
                  )}
                </div>

                {/* Editable Fields */}
                <div className="p-5 space-y-4">
                  <div className="text-xs font-semibold text-slate-700 uppercase tracking-wide">
                    Filled &amp; Flagged Fields
                  </div>
                  <div className="space-y-3 max-h-[420px] overflow-y-auto pr-1">
                    {fields.length === 0 ? (
                      <div className="text-xs text-slate-500">
                        No fields captured automatically. Use <strong>Open in Browser</strong> to inspect or complete manually.
                      </div>
                    ) : (
                      fields.map((f, idx) => (
                        <div
                          key={f.field_id + idx}
                          className={`rounded-lg border p-2.5 ${
                            f.is_uncertain ? 'border-amber-300 bg-amber-50/60' : 'border-slate-200 bg-white'
                          }`}
                        >
                          <div className="flex items-center justify-between text-xs mb-1">
                            <label className="font-medium text-slate-800">{f.label}</label>
                            {f.is_uncertain && (
                              <span className="text-[10px] font-semibold uppercase text-amber-700">Needs Input</span>
                            )}
                          </div>
                          {f.field_type === 'file' ? (
                            <div className="text-xs text-emerald-700 font-medium">{f.value}</div>
                          ) : (
                            <input
                              type="text"
                              value={f.value}
                              onChange={(e) => updateField(draft.id, idx, e.target.value)}
                              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                            />
                          )}
                          {f.note && <div className="mt-1 text-[11px] text-amber-700">{f.note}</div>}
                        </div>
                      ))
                    )}
                  </div>

                  {/* Hard approval checkbox */}
                  <div className="border-t border-slate-200 pt-4 space-y-3">
                    <label className="flex items-start gap-2 text-xs text-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={(e) => setConfirmed((p) => ({ ...p, [draft.id]: e.target.checked }))}
                        className="mt-0.5 rounded border-slate-300"
                      />
                      <span>
                        I have reviewed the screenshot, fields, and tailored resume PDF, and confirm all information is truthful and ready to submit.
                      </span>
                    </label>

                    <div className="flex flex-wrap gap-2">
                      <button
                        disabled={!isChecked || busyId === draft.id}
                        onClick={async () => {
                          setBusyId(draft.id);
                          setBanner(null);
                          try {
                            const res = await api.approveAndSubmit(draft.id, fields);
                            setBanner({
                              type: res.result.status === 'submitted' ? 'ok' : 'err',
                              text:
                                res.result.status === 'submitted'
                                  ? `Application submitted for ${draft.company} & queued for Google Sheets sync!`
                                  : res.result.error || 'Needs manual completion in browser.',
                            });
                            await load();
                            onChanged();
                          } catch (err) {
                            setBanner({ type: 'err', text: err instanceof Error ? err.message : 'Submit failed' });
                          } finally {
                            setBusyId(null);
                          }
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                      >
                        {busyId === draft.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        )}
                        Approve &amp; Submit
                      </button>

                      <button
                        onClick={async () => {
                          await api.openBrowser(draft.id);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        Open in Browser
                      </button>

                      <button
                        onClick={async () => {
                          await api.discardDraft(draft.id);
                          await load();
                          onChanged();
                        }}
                        className="ml-auto inline-flex items-center gap-1 rounded-lg px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Discard
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          );
        })
      )}

      {history.length > 0 && (
        <div className="space-y-2">
          <h2 className="text-sm font-semibold text-slate-700">Recent Draft History</h2>
          <div className="rounded-xl border border-slate-200 bg-white divide-y divide-slate-100">
            {history.slice(0, 10).map((d) => (
              <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs">
                <div>
                  <span className="font-semibold text-slate-900">{d.job_title}</span> — {d.company}
                </div>
                <div className="flex items-center gap-3">
                  {d.confirmation_screenshot_url && (
                    <a
                      href={d.confirmation_screenshot_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-indigo-600 hover:underline"
                    >
                      Confirmation
                    </a>
                  )}
                  <StatusBadge status={d.status} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
