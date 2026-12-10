import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Database,
  KeyRound,
  Loader2,
  Save,
  Server,
  Zap,
} from 'lucide-react';
import { fetchSettings, testGeminiConnection, updateSettings } from '../api';
import type { GeminiTestResponse, HealthResponse, SettingsResponse } from '../types';

interface SettingsViewProps {
  health: HealthResponse | null;
  onSettingsUpdated: () => Promise<void>;
}

export function SettingsView({ health, onSettingsUpdated }: SettingsViewProps) {
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [selectedModel, setSelectedModel] = useState('gemini-2.5-flash');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testingGemini, setTestingGemini] = useState(false);
  const [geminiTestResult, setGeminiTestResult] = useState<GeminiTestResponse | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchSettings()
      .then((data) => {
        if (!active) return;
        setSettings(data);
        setSelectedModel(data.gemini_model);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Could not load settings from backend.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const payload: { gemini_model?: string; gemini_api_key?: string } = {
        gemini_model: selectedModel,
      };
      if (apiKeyInput.trim()) {
        payload.gemini_api_key = apiKeyInput.trim();
      }
      const result = await updateSettings(payload);
      setSettings((prev) =>
        prev
          ? {
              ...prev,
              gemini_configured: result.gemini_configured,
              gemini_key_preview: result.gemini_key_preview,
              gemini_model: result.gemini_model,
            }
          : null
      );
      setApiKeyInput('');
      await onSettingsUpdated();
      setMessage('Settings saved securely to backend/.env.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleTestGemini = async () => {
    setTestingGemini(true);
    setGeminiTestResult(null);
    try {
      const res = await testGeminiConnection();
      setGeminiTestResult(res);
      if (res.ok && res.available_models && res.available_models.length > 0) {
        setSettings((prev) =>
          prev ? { ...prev, available_models: res.available_models! } : prev
        );
      }
    } catch (err) {
      setGeminiTestResult({
        ok: false,
        model: selectedModel,
        latency_ms: null,
        response_text: null,
        error: err instanceof Error ? err.message : 'Failed to reach backend test endpoint.',
      });
    } finally {
      setTestingGemini(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your backend Google Gemini configuration securely. API keys are stored only in{' '}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">backend/.env</code> and never exposed to frontend code.
        </p>
      </div>

      {/* Backend Connection Status */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-indigo-50 p-2 text-indigo-700">
              <Server className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">FastAPI & LangGraph Backend</h2>
              <p className="text-xs text-slate-500">
                {health
                  ? `Connected • ${health.agents_count} agents registered`
                  : 'Waiting for backend connection'}
              </p>
            </div>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              health ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
            }`}
          >
            {health ? 'Connected' : 'Offline'}
          </span>
        </div>
      </div>

      {/* PostgreSQL Database Status */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-blue-50 p-2 text-blue-700">
              <Database className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">PostgreSQL Database</h2>
              <p className="text-xs text-slate-500">
                Target: {settings?.database_preview ?? health?.database_preview ?? 'backend/.env DATABASE_URL'}
              </p>
            </div>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              (settings?.database_connected ?? health?.database_connected)
                ? 'bg-emerald-50 text-emerald-700'
                : 'bg-rose-50 text-rose-700'
            }`}
          >
            {(settings?.database_connected ?? health?.database_connected) ? 'Connected' : 'Connection Error'}
          </span>
        </div>

        {(settings?.database_error ?? health?.database_error) && (
          <div
            role="alert"
            className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900"
          >
            <p className="font-semibold">Database error:</p>
            <p className="mt-0.5">{settings?.database_error ?? health?.database_error}</p>
            <p className="mt-1.5 text-rose-800">
              Update <code className="rounded bg-rose-100 px-1">DATABASE_URL</code> in{' '}
              <code className="rounded bg-rose-100 px-1">backend/.env</code> or start PostgreSQL with{' '}
              <code className="rounded bg-rose-100 px-1">docker compose up -d</code>, then run{' '}
              <code className="rounded bg-rose-100 px-1">python init_db.py</code>.
            </p>
          </div>
        )}
      </div>

      {/* Gemini Configuration Form */}
      <form
        onSubmit={handleSave}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-5"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <KeyRound className="h-5 w-5 text-purple-600" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">Google Gemini API Settings</h2>
          </div>

          {!loading && settings && (
            <span
              className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                settings.gemini_configured
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                  : 'border-amber-200 bg-amber-50 text-amber-800'
              }`}
            >
              {settings.gemini_configured
                ? `Configured (${settings.gemini_key_preview})`
                : 'Not configured'}
            </span>
          )}
        </div>

        <div className="space-y-4">
          <div>
            <label htmlFor="gemini-key-input" className="block text-sm font-medium text-slate-800">
              Gemini API Key
            </label>
            <input
              id="gemini-key-input"
              type="password"
              autoComplete="off"
              placeholder={
                settings?.gemini_configured
                  ? 'Enter a new key to replace the saved key'
                  : 'Paste your GEMINI_API_KEY here (starts with AIza...)'
              }
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 shadow-xs focus:border-indigo-500"
            />
            <p className="mt-1.5 text-xs text-slate-500">
              Leave blank if you only want to change the model and keep your existing key. You can also edit{' '}
              <code className="rounded bg-slate-100 px-1 py-0.5">backend/.env</code> directly.
            </p>
          </div>

          <div>
            <label htmlFor="gemini-model-select" className="block text-sm font-medium text-slate-800">
              Gemini Model
            </label>
            <select
              id="gemini-model-select"
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-xs focus:border-indigo-500"
            >
              {(settings?.available_models ?? ['gemini-2.5-flash', 'gemini-2.5-pro', 'gemini-2.0-flash']).map(
                (modelName) => (
                  <option key={modelName} value={modelName}>
                    {modelName}
                  </option>
                )
              )}
            </select>
          </div>
        </div>

        {message && (
          <div
            role="status"
            className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
          >
            <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            <span>{message}</span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900"
          >
            <AlertCircle className="h-4 w-4 text-rose-600" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {geminiTestResult && (
          <div
            role="status"
            className={`rounded-xl border p-3.5 text-xs ${
              geminiTestResult.ok
                ? 'border-emerald-200 bg-emerald-50 text-emerald-950'
                : 'border-rose-200 bg-rose-50 text-rose-950'
            }`}
          >
            {geminiTestResult.ok ? (
              <div className="space-y-1">
                <p className="font-semibold">
                  Gemini connection succeeded ({geminiTestResult.model} • {geminiTestResult.latency_ms} ms)
                </p>
                <p className="text-emerald-800">
                  Test reply: <span className="font-mono">{geminiTestResult.response_text}</span>
                </p>
              </div>
            ) : (
              <div className="space-y-1">
                <p className="font-semibold">Gemini connection test failed ({geminiTestResult.model})</p>
                <p>{geminiTestResult.error}</p>
              </div>
            )}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-end gap-3">
          <button
            type="button"
            disabled={testingGemini}
            onClick={handleTestGemini}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 shadow-xs transition hover:bg-slate-50 disabled:opacity-50"
          >
            {testingGemini ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Testing Gemini...
              </>
            ) : (
              <>
                <Zap className="h-4 w-4 text-purple-600" aria-hidden="true" />
                Test Gemini Connection
              </>
            )}
          </button>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:opacity-95 disabled:opacity-50"
          >
            {saving ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Saving...
              </>
            ) : (
              <>
                <Save className="h-4 w-4" aria-hidden="true" />
                Save Backend Settings
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
