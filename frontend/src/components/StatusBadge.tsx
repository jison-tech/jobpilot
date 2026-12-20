import React from 'react';
import type { JobStatus } from '../types';

const STATUS_MAP: Record<string, string> = {
  discovered: 'bg-slate-100 text-slate-700 border-slate-200',
  shortlisted: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  applying: 'bg-amber-50 text-amber-700 border-amber-200',
  applied: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
  interview: 'bg-violet-50 text-violet-700 border-violet-200',
  archived: 'bg-slate-100 text-slate-500 border-slate-200',
  awaiting_approval: 'bg-amber-50 text-amber-700 border-amber-200',
  needs_manual_action: 'bg-orange-50 text-orange-700 border-orange-200',
  submitted: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
  discarded: 'bg-slate-100 text-slate-500 border-slate-200',
};

export const StatusBadge: React.FC<{ status: JobStatus | string }> = ({ status }) => {
  const cls = STATUS_MAP[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  const label = status.replace(/_/g, ' ');
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}>
      {label}
    </span>
  );
};

export const PolicyBadge: React.FC<{ mode: string }> = ({ mode }) => {
  if (mode === 'api_supported') {
    return (
      <span className="inline-flex items-center rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700 border border-emerald-200">
        API
      </span>
    );
  }
  if (mode === 'manual_only') {
    return (
      <span className="inline-flex items-center rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-700 border border-amber-200">
        Manual Only
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600 border border-slate-200">
      Standard
    </span>
  );
};
