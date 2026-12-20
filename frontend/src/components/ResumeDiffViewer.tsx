import React from 'react';
import { AlertTriangle, CheckCircle2, FileDown } from 'lucide-react';
import type { ResumeVariant } from '../types';

export const ResumeDiffViewer: React.FC<{ variant: ResumeVariant }> = ({ variant }) => {
  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {variant.is_grounded_ok ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Fact-Grounding Passed (0 fabricated items)
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-1 text-xs font-medium text-amber-700">
              <AlertTriangle className="h-3.5 w-3.5" />
              {variant.warnings.length} Grounding Warning(s) — Review Required
            </span>
          )}
        </div>
        {variant.pdf_url && (
          <a
            href={variant.pdf_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <FileDown className="h-3.5 w-3.5" />
            Open Tailored PDF
          </a>
        )}
      </div>

      {variant.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 space-y-1">
          <div className="text-xs font-semibold text-amber-900">Flagged Unverified Claims</div>
          {variant.warnings.map((w, i) => (
            <div key={i} className="text-xs text-amber-800">
              • <span className="font-medium">{w.section}:</span> {w.message}
            </div>
          ))}
        </div>
      )}

      {variant.diff.tailoring_rationale && (
        <div className="rounded-lg bg-white p-3 border border-slate-200 text-xs text-slate-600">
          <span className="font-semibold text-slate-800">Tailoring notes: </span>
          {variant.diff.tailoring_rationale}
        </div>
      )}

      {(variant.diff.projects || []).concat(variant.diff.experience || []).map((section) => (
        <div key={section.id} className="rounded-lg border border-slate-200 bg-white overflow-hidden">
          <div className="bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-700 border-b border-slate-200">
            {section.label}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-200 text-xs">
            <div className="p-3">
              <div className="mb-1.5 font-medium text-slate-400 uppercase tracking-wider text-[10px]">Master Profile</div>
              <ul className="space-y-1.5 text-slate-600 list-disc pl-4">
                {section.original_bullets.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            </div>
            <div className="p-3 bg-indigo-50/20">
              <div className="mb-1.5 font-medium text-indigo-600 uppercase tracking-wider text-[10px]">Tailored Output</div>
              <ul className="space-y-1.5 text-slate-800 list-disc pl-4">
                {section.tailored_bullets.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};
