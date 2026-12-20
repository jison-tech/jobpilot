import React, { useEffect, useState } from 'react';
import { Upload, CheckCircle2, Lock, Loader2, AlertCircle } from 'lucide-react';
import { api } from '../api/client';
import type { MasterProfileData } from '../types';

export const ProfilePage: React.FC = () => {
  const [profile, setProfile] = useState<MasterProfileData | null>(null);
  const [rawJson, setRawJson] = useState('');
  const [verified, setVerified] = useState(false);
  const [sourceFilename, setSourceFilename] = useState('');
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = async () => {
    const res = await api.getProfile();
    setProfile(res.profile);
    setRawJson(JSON.stringify(res.profile, null, 2));
    setVerified(res.is_verified_by_user);
    setSourceFilename(res.source_filename || '');
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setMsg(null);
    try {
      await api.uploadResume(file);
      await load();
      setMsg({
        type: 'ok',
        text: 'Resume parsed into your draft Master Profile! Review every field below carefully, then click "Confirm & Lock Master Profile".',
      });
    } catch (err) {
      setMsg({ type: 'err', text: err instanceof Error ? err.message : 'Upload failed' });
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async (lockVerified: boolean) => {
    setSaving(true);
    setMsg(null);
    try {
      const parsed: MasterProfileData = JSON.parse(rawJson);
      await api.saveProfile(parsed, lockVerified);
      setProfile(parsed);
      setVerified(lockVerified);
      setMsg({
        type: 'ok',
        text: lockVerified
          ? 'Master Profile confirmed & locked! Tailored resumes will strictly ground against these facts.'
          : 'Draft saved.',
      });
    } catch (err) {
      setMsg({ type: 'err', text: err instanceof Error ? err.message : 'Invalid JSON or save error' });
    } finally {
      setSaving(false);
    }
  };

  if (!profile) return <div className="text-sm text-slate-500">Loading profile...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Master Profile (Single Source of Truth)</h1>
          <p className="text-sm text-slate-500">
            Upload your existing resume, verify every extracted fact, and lock it. Nothing outside this profile is ever fabricated.
          </p>
        </div>
        {verified ? (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-semibold text-emerald-700">
            <CheckCircle2 className="h-4 w-4" />
            Verified &amp; Locked
          </span>
        ) : (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-semibold text-amber-700">
            <AlertCircle className="h-4 w-4" />
            Unverified Draft
          </span>
        )}
      </div>

      {/* Upload Box */}
      <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-white p-8 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
        {uploading ? (
          <Loader2 className="h-8 w-8 animate-spin text-indigo-600 mb-2" />
        ) : (
          <Upload className="h-8 w-8 text-indigo-600 mb-2" />
        )}
        <div className="text-sm font-semibold text-slate-800">
          {uploading ? 'Parsing resume with Gemini...' : 'Upload Your Resume (PDF, DOCX, TXT, MD)'}
        </div>
        <div className="mt-1 text-xs text-slate-500">
          {sourceFilename ? `Last uploaded: ${sourceFilename}` : 'Max 10 MB • Parsed locally & sent only to your configured Gemini key'}
        </div>
        <input type="file" accept=".pdf,.docx,.doc,.txt,.md" className="hidden" onChange={handleUpload} disabled={uploading} />
      </label>

      {msg && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            msg.type === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-rose-50 border-rose-200 text-rose-800'
          }`}
        >
          {msg.text}
        </div>
      )}

      {/* Structured JSON Editor */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Verified Profile JSON</h2>
            <p className="text-xs text-slate-500">
              Edit contact details, skills, projects, experience bullets, graduation year, and standard application answers directly.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              disabled={saving}
              onClick={() => handleSave(false)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Save Draft
            </button>
            <button
              disabled={saving}
              onClick={() => handleSave(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              <Lock className="h-3.5 w-3.5" />
              Confirm &amp; Lock Master Profile
            </button>
          </div>
        </div>
        <textarea
          rows={24}
          value={rawJson}
          onChange={(e) => setRawJson(e.target.value)}
          spellCheck={false}
          className="w-full rounded-lg border border-slate-300 bg-slate-950 p-4 font-mono text-xs text-emerald-200 focus:border-indigo-500 focus:outline-none"
        />
      </div>
    </div>
  );
};
