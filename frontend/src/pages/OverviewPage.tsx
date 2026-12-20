import React, { useEffect, useState } from 'react';
import {
  Briefcase,
  Sparkles,
  Send,
  CheckCircle2,
  XCircle,
  Calendar,
  Plus,
  RefreshCw,
  Sheet,
  ShieldAlert,
  Loader2,
  Bot,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api/client';
import type { JobStats, SyncStatus } from '../types';
import type { NavPage } from '../components/Layout';

interface OverviewPageProps {
  stats: JobStats;
  onRefresh: () => void;
  onNavigate: (page: NavPage, initialStatus?: string) => void;
  onOpenAddJob: () => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ stats, onRefresh, onNavigate, onOpenAddJob }) => {
  const [sync, setSync] = useState<SyncStatus | null>(null);
  const [discovering, setDiscovering] = useState(false);
  const [runSummary, setRunSummary] = useState('');
  const [geminiOk, setGeminiOk] = useState<boolean | null>(null);
  const [apRunning, setApRunning] = useState(false);
  const [apEnabled, setApEnabled] = useState(false);
  const [apInterval, setApInterval] = useState(12);
  const [apPrepareForms, setApPrepareForms] = useState(false);
  const [apSummary, setApSummary] = useState<Record<string, unknown>>({});

  useEffect(() => {
    api.getSyncStatus().then(setSync).catch(() => {});
    api.getSettings().then((s) => setGeminiOk(s.gemini_configured)).catch(() => {});
    api.getAutopilotStatus().then((st) => {
      setApRunning(st.running);
      setApEnabled(st.schedule_enabled);
      setApInterval(st.interval_hours);
      setApPrepareForms(st.auto_prepare_forms);
      setApSummary(st.last_summary || {});
    }).catch(() => {});
  }, []);

  const handleDiscover = async () => {
    setDiscovering(true);
    setRunSummary('');
    try {
      const run = await api.runDiscovery(true, false);
      setRunSummary(
        `Checked ${run.sources_checked} boards • Found ${run.raw_found} • Saved ${run.new_saved} new • Skipped ${run.duplicates_skipped} duplicates & ${run.filtered_out} non-matching.`,
      );
      onRefresh();
    } catch (err) {
      setRunSummary(`Discovery failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setDiscovering(false);
    }
  };

  const cards = [
    { label: 'Discovered', value: stats.discovered, status: 'discovered', icon: Briefcase, color: 'text-slate-700 bg-slate-100' },
    { label: 'Shortlisted', value: stats.shortlisted, status: 'shortlisted', icon: Sparkles, color: 'text-indigo-700 bg-indigo-50' },
    { label: 'Awaiting Approval', value: stats.awaiting_approval, nav: 'approvals' as NavPage, icon: Send, color: 'text-amber-700 bg-amber-50' },
    { label: 'Applied', value: stats.applied, status: 'applied', icon: CheckCircle2, color: 'text-emerald-700 bg-emerald-50' },
    { label: 'Interviews', value: stats.interview, status: 'interview', icon: Calendar, color: 'text-violet-700 bg-violet-50' },
    { label: 'Rejected', value: stats.rejected, status: 'rejected', icon: XCircle, color: 'text-rose-700 bg-rose-50' },
  ];

  const maxBar = Math.max(1, stats.discovered, stats.shortlisted, stats.applied, stats.interview, stats.rejected);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard Overview</h1>
          <p className="text-sm text-slate-500">
            AI / ML Engineer, Python &amp; Frontend fresher roles across Chennai, Bengaluru &amp; Coimbatore.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={onOpenAddJob}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-4 w-4" />
            Paste Job URL
          </button>
          <button
            onClick={handleDiscover}
            disabled={discovering}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {discovering ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
            {discovering ? 'Discovering...' : 'Discover Jobs'}
          </button>
        </div>
      </div>

      {geminiOk === false && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <ShieldAlert className="h-5 w-5 shrink-0 mt-0.5 text-amber-600" />
          <div>
            <strong>Add your Gemini API key</strong> in <code className="rounded bg-amber-100 px-1.5 py-0.5 text-xs">.env.local</code> (project root) and restart the backend to enable resume parsing, JD scoring, and tailored resume generation.
          </div>
        </div>
      )}

      {runSummary && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800">
          {runSummary}
        </div>
      )}

      {/* Autopilot Pipeline Card */}
      <div className="rounded-xl border border-indigo-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Bot className="h-5 w-5 text-indigo-600" />
              Autopilot Pipeline
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Runs <strong>Discover → Analyze → Tailor PDF → Optional Pre-fill → Sync Sheet</strong> automatically while your PC is on.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[11px] font-medium text-emerald-700">
            <ShieldCheck className="h-3.5 w-3.5" />
            Stops Before Submit (Human Approval)
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-700">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={apEnabled}
              onChange={async (e) => {
                const next = e.target.checked;
                setApEnabled(next);
                await api.updateAutopilotSchedule({
                  schedule_enabled: next,
                  interval_hours: apInterval,
                  auto_prepare_forms: apPrepareForms,
                });
              }}
              className="rounded border-slate-300"
            />
            <span>Run automatically every</span>
          </label>
          <select
            value={apInterval}
            onChange={async (e) => {
              const hrs = Number(e.target.value);
              setApInterval(hrs);
              await api.updateAutopilotSchedule({
                schedule_enabled: apEnabled,
                interval_hours: hrs,
                auto_prepare_forms: apPrepareForms,
              });
            }}
            className="rounded-lg border border-slate-300 px-2 py-1 text-xs"
          >
            <option value={6}>6 hours</option>
            <option value={12}>12 hours</option>
            <option value={24}>24 hours</option>
          </select>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={apPrepareForms}
              onChange={async (e) => {
                const next = e.target.checked;
                setApPrepareForms(next);
                await api.updateAutopilotSchedule({
                  schedule_enabled: apEnabled,
                  interval_hours: apInterval,
                  auto_prepare_forms: next,
                });
              }}
              className="rounded border-slate-300"
            />
            <span>Also pre-fill ATS forms for Approval Queue</span>
          </label>

          <button
            disabled={apRunning}
            onClick={async () => {
              setApRunning(true);
              setRunSummary('');
              try {
                const res = await api.runAutopilot(apPrepareForms);
                if (res.summary) {
                  setApSummary(res.summary);
                  setRunSummary(
                    `Autopilot done: ${res.summary.new_discovered ?? 0} new • ${res.summary.analyzed ?? 0} analyzed • ${res.summary.shortlisted ?? 0} shortlisted • ${res.summary.resumes_tailored ?? 0} PDFs tailored • ${res.summary.forms_prepared ?? 0} forms ready • ${res.summary.sheets_synced ?? 0} synced to Sheet.`,
                  );
                } else if (res.error) {
                  setRunSummary(`Autopilot: ${res.error}`);
                }
                onRefresh();
                api.getSyncStatus().then(setSync).catch(() => {});
              } catch (err) {
                setRunSummary(`Autopilot failed: ${err instanceof Error ? err.message : String(err)}`);
              } finally {
                setApRunning(false);
              }
            }}
            className="ml-auto inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {apRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Bot className="h-3.5 w-3.5" />}
            {apRunning ? 'Running Autopilot...' : 'Run Autopilot Now'}
          </button>
        </div>

        {Object.keys(apSummary).length > 0 && (
          <div className="flex flex-wrap gap-3 text-[11px] text-slate-600 pt-2 border-t border-slate-100">
            <span>New: <strong>{String(apSummary.new_discovered ?? 0)}</strong></span>
            <span>Analyzed: <strong>{String(apSummary.analyzed ?? 0)}</strong></span>
            <span>Shortlisted: <strong>{String(apSummary.shortlisted ?? 0)}</strong></span>
            <span>Tailored PDFs: <strong>{String(apSummary.resumes_tailored ?? 0)}</strong></span>
            <span>Forms Ready: <strong>{String(apSummary.forms_prepared ?? 0)}</strong></span>
            <span>Needs CAPTCHA/Manual: <strong>{String(apSummary.needs_manual_action ?? 0)}</strong></span>
            <span>Synced to Sheet: <strong>{String(apSummary.sheets_synced ?? 0)}</strong></span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        {cards.map(({ label, value, status, nav, icon: Icon, color }) => (
          <button
            key={label}
            onClick={() => (nav ? onNavigate(nav) : onNavigate('pipeline', status))}
            className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-indigo-300 hover:shadow"
          >
            <div>
              <div className="text-xs font-medium text-slate-500">{label}</div>
              <div className="mt-1 text-3xl font-bold text-slate-900">{value}</div>
            </div>
            <div className={`rounded-xl p-3 ${color}`}>
              <Icon className="h-5 w-5" />
            </div>
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Funnel */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Pipeline Funnel</h2>
          {[
            { label: 'Discovered', value: stats.discovered, bar: 'bg-slate-400' },
            { label: 'Shortlisted', value: stats.shortlisted, bar: 'bg-indigo-500' },
            { label: 'Applied', value: stats.applied, bar: 'bg-emerald-500' },
            { label: 'Interviews', value: stats.interview, bar: 'bg-violet-500' },
            { label: 'Rejected', value: stats.rejected, bar: 'bg-rose-400' },
          ].map((row) => (
            <div key={row.label} className="space-y-1">
              <div className="flex justify-between text-xs text-slate-600">
                <span>{row.label}</span>
                <span className="font-semibold text-slate-900">{row.value}</span>
              </div>
              <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-full rounded-full ${row.bar} transition-all`}
                  style={{ width: `${Math.max(row.value > 0 ? 4 : 0, (row.value / maxBar) * 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>

        {/* Google Sheets Sync Status */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Sheet className="h-4 w-4 text-emerald-600" />
              Google Sheets Sync
            </h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                sync?.configured ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'
              }`}
            >
              {sync?.configured ? `Active (${sync.backend})` : 'Local SQLite Only'}
            </span>
          </div>
          <p className="text-xs text-slate-600">
            All status changes are saved locally in SQLite first and queued for upsert to your <strong>private</strong> Google Sheet via Apps Script webhook.
          </p>
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
              <div className="text-lg font-bold text-slate-900">{sync?.synced ?? 0}</div>
              <div className="text-[11px] text-slate-500">Synced</div>
            </div>
            <div className="rounded-lg bg-amber-50 p-3 border border-amber-200">
              <div className="text-lg font-bold text-amber-800">{sync?.pending ?? 0}</div>
              <div className="text-[11px] text-amber-700">Pending</div>
            </div>
            <div className="rounded-lg bg-rose-50 p-3 border border-rose-200">
              <div className="text-lg font-bold text-rose-800">{sync?.failed ?? 0}</div>
              <div className="text-[11px] text-rose-700">Failed</div>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => onNavigate('settings')}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Setup Webhook Guide
            </button>
            <button
              onClick={async () => {
                await api.flushSync();
                setSync(await api.getSyncStatus());
              }}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
            >
              Sync Now
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
