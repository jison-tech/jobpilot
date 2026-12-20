import React, { useEffect, useState } from 'react';
import { RefreshCw, Plus, Trash2, CheckCircle2, Loader2, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';
import type { CompanySource, DiscoveryRun } from '../types';

export const SourcesPage: React.FC<{ onDiscovered: () => void }> = ({ onDiscovered }) => {
  const [sources, setSources] = useState<CompanySource[]>([]);
  const [runs, setRuns] = useState<DiscoveryRun[]>([]);
  const [company, setCompany] = useState('');
  const [atsType, setAtsType] = useState('greenhouse');
  const [slug, setSlug] = useState('');
  const [discovering, setDiscovering] = useState(false);
  const [testResult, setTestResult] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState('');

  const load = async () => {
    const [s, r] = await Promise.all([api.listSources(), api.listRuns()]);
    setSources(s.items);
    setRuns(r.items);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg('');
    try {
      await api.createSource({ company_name: company, ats_type: atsType, board_slug: slug });
      setCompany('');
      setSlug('');
      await load();
      setMsg('Company board added.');
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Failed to add board');
    }
  };

  const handleDiscover = async () => {
    setDiscovering(true);
    setMsg('');
    try {
      const run = await api.runDiscovery(true, false);
      setMsg(
        `Discovery finished: ${run.raw_found} found, ${run.new_saved} new saved, ${run.duplicates_skipped} duplicates skipped, ${run.filtered_out} filtered out.`,
      );
      await load();
      onDiscovered();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Discovery failed');
    } finally {
      setDiscovering(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Sources &amp; Company Boards</h1>
          <p className="text-sm text-slate-500">
            Compliant public ATS APIs (Greenhouse, Lever, Ashby, SmartRecruiters, Workable).
          </p>
        </div>
        <button
          onClick={handleDiscover}
          disabled={discovering}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {discovering ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
          {discovering ? 'Running...' : 'Run Discovery Now'}
        </button>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
        <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5 text-emerald-600" />
        <span>
          <strong>Website Restrictions Respected:</strong> LinkedIn, Naukri, Indeed, Internshala, Wellfound, and Glassdoor are blocked from automated scraping. Use <strong>Paste Job URL</strong> or optional email-alert digests for those sites.
        </span>
      </div>

      {msg && <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800">{msg}</div>}

      {/* Add Form */}
      <form onSubmit={handleAdd} className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-4">
        <input
          required
          value={company}
          onChange={(e) => setCompany(e.target.value)}
          placeholder="Company name (e.g. Swiggy)"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <select
          value={atsType}
          onChange={(e) => setAtsType(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        >
          <option value="greenhouse">Greenhouse</option>
          <option value="lever">Lever</option>
          <option value="ashby">Ashby</option>
          <option value="smartrecruiters">SmartRecruiters</option>
          <option value="workable">Workable</option>
        </select>
        <input
          required
          value={slug}
          onChange={(e) => setSlug(e.target.value)}
          placeholder="Board slug (e.g. razorpay)"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          <Plus className="h-4 w-4" />
          Add Board
        </button>
      </form>

      {/* Sources Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Enabled</th>
              <th className="px-4 py-3">Company</th>
              <th className="px-4 py-3">ATS / Slug</th>
              <th className="px-4 py-3">Last Count</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sources.map((s) => (
              <tr key={s.id}>
                <td className="px-4 py-3">
                  <input
                    type="checkbox"
                    checked={s.enabled}
                    onChange={async (e) => {
                      await api.toggleSource(s.id, e.target.checked);
                      await load();
                    }}
                    className="rounded border-slate-300"
                  />
                </td>
                <td className="px-4 py-3 font-medium text-slate-900">{s.company_name}</td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  <span className="font-semibold uppercase">{s.ats_type}</span>: {s.board_slug}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{s.last_job_count}</td>
                <td className="px-4 py-3 text-xs">
                  {testResult[s.id] ? (
                    <span className="text-indigo-700">{testResult[s.id]}</span>
                  ) : s.last_error ? (
                    <span className="text-rose-600 truncate max-w-[180px] block" title={s.last_error}>
                      {s.last_error}
                    </span>
                  ) : s.last_synced_at ? (
                    <span className="inline-flex items-center gap-1 text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" /> OK
                    </span>
                  ) : (
                    <span className="text-slate-400">Not run</span>
                  )}
                </td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button
                    onClick={async () => {
                      setTestResult((p) => ({ ...p, [s.id]: 'Testing...' }));
                      const res = await api.testSource(s.id);
                      setTestResult((p) => ({
                        ...p,
                        [s.id]: res.ok ? `OK (${res.count} jobs)` : `Err: ${res.error}`,
                      }));
                    }}
                    className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Test
                  </button>
                  <button
                    onClick={async () => {
                      await api.deleteSource(s.id);
                      await load();
                    }}
                    className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4 inline" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Run History */}
      {runs.length > 0 && (
        <div className="space-y-2">
          <h2 className="text-sm font-semibold text-slate-700">Recent Discovery Runs</h2>
          <div className="rounded-xl border border-slate-200 bg-white divide-y divide-slate-100 text-xs">
            {runs.slice(0, 6).map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5">
                <span className="font-medium text-slate-800">Run #{r.id}</span>
                <span className="text-slate-600">
                  {r.sources_checked} boards • {r.raw_found} raw •{' '}
                  <strong className="text-emerald-700">{r.new_saved} saved</strong> • {r.duplicates_skipped} dup •{' '}
                  {r.filtered_out} filtered
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
