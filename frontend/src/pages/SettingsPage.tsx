import React, { useEffect, useState } from 'react';
import { Sparkles, Sheet, Save, CheckCircle2, AlertCircle } from 'lucide-react';
import { api } from '../api/client';

export const SettingsPage: React.FC = () => {
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [geminiConfigured, setGeminiConfigured] = useState(false);
  const [sheetConfigured, setSheetConfigured] = useState(false);
  const [sheetBackend, setSheetBackend] = useState('disabled');
  const [geminiTest, setGeminiTest] = useState('');
  const [sheetTest, setSheetTest] = useState('');
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    api.getSettings().then((res) => {
      setValues(res.values);
      setGeminiConfigured(res.gemini_configured);
      setSheetConfigured(res.sheet_webhook_configured);
      setSheetBackend(res.sheet_backend);
    });
  }, []);

  const handleSave = async () => {
    setSavedMsg('');
    await api.updateSettings(values);
    setSavedMsg('Filter & model preferences saved.');
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings &amp; Integrations</h1>
        <p className="text-sm text-slate-500">
          API keys stay safely in <code className="rounded bg-slate-200 px-1.5 py-0.5 text-xs">.env.local</code> at project root.
        </p>
      </div>

      {/* Gemini Health */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            Gemini API
          </h2>
          {geminiConfigured ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> Key detected in .env.local
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
              <AlertCircle className="h-3.5 w-3.5" /> Missing GEMINI_API_KEY
            </span>
          )}
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
          <div>
            <label className="mb-1 block font-medium text-slate-700">Fast Model (Scoring / Parsing)</label>
            <input
              type="text"
              value={String(values.gemini_model_fast || 'gemini-3.5-flash-lite')}
              onChange={(e) => setValues((v) => ({ ...v, gemini_model_fast: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-slate-700">Tailor Model (Optional Pro)</label>
            <input
              type="text"
              value={String(values.gemini_model_tailor || 'gemini-3.5-flash-lite')}
              onChange={(e) => setValues((v) => ({ ...v, gemini_model_tailor: e.target.value }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={async () => {
              setGeminiTest('Testing...');
              const res = await api.testGemini();
              setGeminiTest(res.ok ? `Connected (${res.model}): ${res.reply}` : `Failed: ${res.error}`);
            }}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Test Gemini Connection
          </button>
          {geminiTest && <span className="text-xs text-slate-600">{geminiTest}</span>}
        </div>
      </div>

      {/* Targeting Preferences */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Targeting &amp; Eligibility Defaults</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 text-xs">
          <div>
            <label className="mb-1 block font-medium text-slate-700">Target Cities (comma-separated)</label>
            <input
              type="text"
              value={Array.isArray(values.target_cities) ? values.target_cities.join(', ') : ''}
              onChange={(e) =>
                setValues((v) => ({
                  ...v,
                  target_cities: e.target.value
                    .split(',')
                    .map((s) => s.trim())
                    .filter(Boolean),
                }))
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-slate-700">Graduation Year</label>
            <input
              type="number"
              value={Number(values.grad_year ?? 2027)}
              onChange={(e) => setValues((v) => ({ ...v, grad_year: Number(e.target.value) }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-slate-700">Max Experience (YOE)</label>
            <input
              type="number"
              min={0}
              max={5}
              value={Number(values.max_yoe ?? 1)}
              onChange={(e) => setValues((v) => ({ ...v, max_yoe: Number(e.target.value) }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block font-medium text-slate-700">Auto-Shortlist Score Threshold</label>
            <input
              type="number"
              min={0}
              max={100}
              value={Number(values.min_shortlist_score ?? 65)}
              onChange={(e) => setValues((v) => ({ ...v, min_shortlist_score: Number(e.target.value) }))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <label className="inline-flex items-center gap-2 text-xs text-slate-700">
          <input
            type="checkbox"
            checked={Boolean(values.allow_remote_india ?? true)}
            onChange={(e) => setValues((v) => ({ ...v, allow_remote_india: e.target.checked }))}
            className="rounded border-slate-300"
          />
          Include Remote (India / Global) fresher roles
        </label>
        <div className="flex items-center gap-3">
          <button
            onClick={handleSave}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Save className="h-3.5 w-3.5" />
            Save Preferences
          </button>
          {savedMsg && <span className="text-xs text-emerald-700">{savedMsg}</span>}
        </div>
      </div>

      {/* Google Sheets Setup Guide */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Sheet className="h-4 w-4 text-emerald-600" />
            Private Google Sheets Sync
          </h2>
          <span className="text-xs text-slate-500">
            Mode: <strong>{sheetBackend}</strong> ({sheetConfigured ? 'configured' : 'optional'})
          </span>
        </div>
        <ol className="list-decimal pl-5 space-y-1 text-xs text-slate-600">
          <li>Create a Google Sheet and keep sharing set to <strong>Private (Only me)</strong> — public edit links do not support API writes and expose personal data.</li>
          <li>Open <strong>Extensions → Apps Script</strong> and paste <code className="rounded bg-slate-100 px-1">backend/scripts/sheets_webhook.gs</code>.</li>
          <li>In <strong>Project Settings → Script Properties</strong>, add <code className="rounded bg-slate-100 px-1">WEBHOOK_SECRET</code>.</li>
          <li>Deploy as <strong>Web app</strong> (Execute as: <em>Me</em>, Access: <em>Anyone</em>).</li>
          <li>Set <code className="rounded bg-slate-100 px-1">SHEET_BACKEND=apps_script</code>, <code className="rounded bg-slate-100 px-1">SHEET_WEBHOOK_URL</code>, and <code className="rounded bg-slate-100 px-1">SHEET_WEBHOOK_SECRET</code> in <code className="rounded bg-slate-100 px-1">.env.local</code>, then restart the backend.</li>
        </ol>
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button
            onClick={async () => {
              setSheetTest('Testing...');
              const res = await api.testSync();
              setSheetTest(res.ok ? `OK: ${res.message}` : `Failed: ${res.message}`);
            }}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Test Webhook
          </button>
          <button
            onClick={async () => {
              setSheetTest('Pushing all jobs...');
              const res = await api.pushAllSync();
              setSheetTest(res.ok ? `Pushed ${res.synced} row(s)` : `Failed: ${res.message}`);
            }}
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            Push All Jobs to Sheet
          </button>
          {sheetTest && <span className="text-xs text-slate-600">{sheetTest}</span>}
        </div>
      </div>
    </div>
  );
};
