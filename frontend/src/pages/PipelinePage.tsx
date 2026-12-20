import React, { useEffect, useState } from 'react';
import { Search, Plus, FileCheck2, ExternalLink } from 'lucide-react';
import { api } from '../api/client';
import type { Job, JobStats } from '../types';
import { PolicyBadge, StatusBadge } from '../components/StatusBadge';

interface PipelinePageProps {
  initialStatus?: string;
  stats: JobStats;
  onSelectJob: (id: number) => void;
  onOpenAddJob: () => void;
  refreshToken: number;
}

const TABS = [
  { id: 'discovered', label: 'Discovered' },
  { id: 'shortlisted', label: 'Shortlisted' },
  { id: 'applied', label: 'Applied' },
  { id: 'interview', label: 'Interviews' },
  { id: 'rejected', label: 'Rejected' },
  { id: 'all', label: 'All' },
];

export const PipelinePage: React.FC<PipelinePageProps> = ({
  initialStatus = 'discovered',
  stats,
  onSelectJob,
  onOpenAddJob,
  refreshToken,
}) => {
  const [tab, setTab] = useState(initialStatus);
  const [search, setSearch] = useState('');
  const [city, setCity] = useState('all');
  const [role, setRole] = useState('all');
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setTab(initialStatus);
  }, [initialStatus]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .listJobs({ status: tab, search: search.trim() || undefined, city, role })
      .then((res) => {
        if (!cancelled) setJobs(res.items);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tab, search, city, role, refreshToken]);

  const tabCount = (id: string) => {
    if (id === 'all') return stats.total;
    return (stats as unknown as Record<string, number>)[id] ?? 0;
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Job Pipeline</h1>
          <p className="text-sm text-slate-500">Review, filter, analyze, tailor resumes, and track every stage.</p>
        </div>
        <button
          onClick={onOpenAddJob}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          Import URL
        </button>
      </div>

      {/* Stage Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
              tab === t.id
                ? 'bg-indigo-600 text-white'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`}
          >
            {t.label}
            <span
              className={`rounded-full px-1.5 py-0.5 text-[11px] ${
                tab === t.id ? 'bg-white/20 text-white' : 'bg-slate-200 text-slate-600'
              }`}
            >
              {tabCount(t.id)}
            </span>
          </button>
        ))}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search role, company, location..."
            className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={city}
          onChange={(e) => setCity(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        >
          <option value="all">All Cities</option>
          <option value="Chennai">Chennai</option>
          <option value="Bengaluru">Bengaluru</option>
          <option value="Coimbatore">Coimbatore</option>
          <option value="Remote">Remote</option>
        </select>
        <select
          value={role}
          onChange={(e) => setRole(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        >
          <option value="all">All Role Tracks</option>
          <option value="AI Engineer">AI Engineer</option>
          <option value="ML Engineer">ML Engineer</option>
          <option value="Python Developer">Python Developer</option>
          <option value="Frontend Developer">Frontend Developer</option>
          <option value="Software Engineer">Software Engineer</option>
        </select>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Role / Company</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Track</th>
                <th className="px-4 py-3">Match</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3 text-right">Resume</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-400">
                    Loading jobs...
                  </td>
                </tr>
              ) : jobs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center text-sm text-slate-500">
                    No jobs in <strong>{tab}</strong> yet. Run <strong>Discover Jobs</strong> or click <strong>Import URL</strong>.
                  </td>
                </tr>
              ) : (
                jobs.map((job) => (
                  <tr
                    key={job.id}
                    onClick={() => onSelectJob(job.id)}
                    className="cursor-pointer transition hover:bg-indigo-50/40"
                  >
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{job.title}</div>
                      <div className="text-xs text-slate-500 flex items-center gap-1.5">
                        {job.company}
                        <a
                          href={job.canonical_url}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="text-slate-400 hover:text-indigo-600"
                        >
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{job.location || '—'}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{job.role_category || '—'}</td>
                    <td className="px-4 py-3">
                      {job.match_score != null ? (
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-bold ${
                            job.match_score >= 70
                              ? 'bg-emerald-50 text-emerald-700'
                              : job.match_score >= 50
                              ? 'bg-amber-50 text-amber-700'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {Math.round(job.match_score)}%
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">Unscored</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={job.status} />
                    </td>
                    <td className="px-4 py-3">
                      <PolicyBadge mode={job.policy_mode} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {job.latest_resume ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                          <FileCheck2 className="h-3.5 w-3.5" />
                          Ready
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
