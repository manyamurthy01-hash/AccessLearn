import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  FileText,
  Image as ImageIcon,
  Layers,
  UploadCloud,
} from 'lucide-react';
import type { HealthResponse, JobRecord, NavTab } from '../types';
import { StatusBadge } from './StatusBadge';

interface DashboardViewProps {
  health: HealthResponse | null;
  healthError: string | null;
  jobs: JobRecord[];
  onNavigate: (tab: NavTab) => void;
  onSelectJob: (jobId: string, targetTab: NavTab) => void;
}

export function DashboardView({
  health,
  healthError,
  jobs,
  onNavigate,
  onSelectJob,
}: DashboardViewProps) {
  const completedCount = jobs.filter((j) => j.status === 'completed').length;
  const activeCount = jobs.filter((j) => j.status === 'processing').length;
  const totalImages = jobs.reduce((acc, j) => acc + (j.document_stats?.image_count ?? 0), 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Accessibility Conversion Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Convert university lectures, slides, and handouts into inclusive formats using seven cooperating AI agents.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onNavigate('upload')}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:opacity-95"
        >
          <UploadCloud className="h-4 w-4" aria-hidden="true" />
          Upload Material
        </button>
      </div>

      {/* System / API Key Alert */}
      {healthError && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
          <div>
            <p className="font-semibold">Backend server unreachable</p>
            <p className="mt-0.5 text-rose-800">
              {healthError}. Make sure the Python FastAPI server is running on port 8000.
            </p>
          </div>
        </div>
      )}

      {health && !health.database_connected && (
        <div
          role="alert"
          className="flex flex-col justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 p-4 sm:flex-row sm:items-center"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
            <div>
              <p className="text-sm font-semibold text-rose-950">
                PostgreSQL database is not connected ({health.database_preview})
              </p>
              <p className="mt-0.5 text-sm text-rose-800">
                {health.database_error || 'Check DATABASE_URL in backend/.env and ensure PostgreSQL is running.'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('settings')}
            className="shrink-0 rounded-lg border border-rose-300 bg-white px-3.5 py-2 text-xs font-semibold text-rose-900 shadow-xs transition hover:bg-rose-100"
          >
            Check Settings
          </button>
        </div>
      )}

      {health && !health.gemini_configured && (
        <div
          role="status"
          className="flex flex-col justify-between gap-4 rounded-xl border border-amber-200 bg-amber-50 p-4 sm:flex-row sm:items-center"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" aria-hidden="true" />
            <div>
              <p className="text-sm font-semibold text-amber-950">
                Google Gemini API key is not configured yet
              </p>
              <p className="mt-0.5 text-sm text-amber-800">
                Document extraction works immediately, and adding your Gemini key enables summaries, easy-English notes, dyslexia formatting, image descriptions, and verification.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('settings')}
            className="shrink-0 rounded-lg border border-amber-300 bg-white px-3.5 py-2 text-xs font-semibold text-amber-900 shadow-xs transition hover:bg-amber-100"
          >
            Configure in Settings
          </button>
        </div>
      )}

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Uploaded Materials
            </span>
            <div className="rounded-lg bg-blue-50 p-2 text-blue-600">
              <FileText className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-900">{jobs.length}</p>
          <p className="mt-1 text-xs text-slate-500">PDF, PPTX, and DOCX files</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Completed Packs
            </span>
            <div className="rounded-lg bg-emerald-50 p-2 text-emerald-600">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-900">{completedCount}</p>
          <p className="mt-1 text-xs text-slate-500">Verified accessible conversions</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Active Workflows
            </span>
            <div className="rounded-lg bg-purple-50 p-2 text-purple-600">
              <Bot className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-900">{activeCount}</p>
          <p className="mt-1 text-xs text-slate-500">7-agent LangGraph runs</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Extracted Figures
            </span>
            <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
              <ImageIcon className="h-4 w-4" aria-hidden="true" />
            </div>
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-900">{totalImages}</p>
          <p className="mt-1 text-xs text-slate-500">Images processed for alt text</p>
        </div>
      </div>

      {/* Quick Start + Recent Jobs */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center gap-2 text-indigo-700">
            <Layers className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">Quick Workflow</h2>
          </div>
          <ol className="mt-4 space-y-3 text-sm text-slate-600">
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">
                1
              </span>
              <span>Upload a course PDF, PowerPoint, or Word document.</span>
            </li>
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">
                2
              </span>
              <span>Monitor all 7 agents live inside the AI Workspace.</span>
            </li>
            <li className="flex gap-2.5">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">
                3
              </span>
              <span>Review, edit, listen to audio, and download accessible study packs.</span>
            </li>
          </ol>

          <div className="mt-5 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onNavigate('workspace')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
            >
              Open AI Workspace
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => onNavigate('help')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              Read Setup Guide
            </button>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Materials</h2>
            {jobs.length > 0 && (
              <button
                type="button"
                onClick={() => onNavigate('files')}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
              >
                View all files
              </button>
            )}
          </div>

          {jobs.length === 0 ? (
            <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
              <UploadCloud className="mx-auto h-9 w-9 text-indigo-500" aria-hidden="true" />
              <p className="mt-3 text-sm font-semibold text-slate-900">
                No educational materials uploaded yet
              </p>
              <p className="mt-1 text-xs text-slate-600">
                Upload a real PDF, PPTX, or DOCX lecture file to start converting it into accessible formats.
              </p>
              <button
                type="button"
                onClick={() => onNavigate('upload')}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700"
              >
                Upload First Document
              </button>
            </div>
          ) : (
            <div className="mt-4 divide-y divide-slate-100">
              {jobs.slice(0, 5).map((job) => (
                <div
                  key={job.id}
                  className="flex flex-col justify-between gap-3 py-3 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900">{job.filename}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {job.file_type.toUpperCase()} • {job.document_stats.word_count.toLocaleString()} words •{' '}
                      {job.current_stage}
                    </p>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <StatusBadge status={job.status} />
                    <button
                      type="button"
                      onClick={() =>
                        onSelectJob(job.id, job.status === 'completed' ? 'results' : 'workspace')
                      }
                      className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
                    >
                      {job.status === 'completed' ? 'Open Results' : 'Inspect'}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
