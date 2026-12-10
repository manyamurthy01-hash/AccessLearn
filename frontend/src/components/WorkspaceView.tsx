import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Eye,
  FileSearch,
  FileText,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Volume2,
} from 'lucide-react';
import type { AgentState, JobRecord, NavTab } from '../types';
import { StatusBadge } from './StatusBadge';

interface WorkspaceViewProps {
  jobs: JobRecord[];
  selectedJob: JobRecord | null;
  onSelectJobId: (id: string) => void;
  onReprocess: (id: string, forceAll?: boolean) => void;
  onNavigate: (tab: NavTab) => void;
  reprocessing: boolean;
}

const DEFAULT_SEVEN_AGENTS: AgentState[] = [
  {
    id: 'supervisor',
    name: 'Supervisor Agent',
    role: 'Coordinates the multi-agent workflow, validates inputs, and aggregates outputs.',
    status: 'idle',
    detail: 'Ready to orchestrate a new document conversion.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
  {
    id: 'document_reader',
    name: 'Document Reader Agent',
    role: 'Extracts text, structure, and embedded images from PDF, PPTX, and DOCX files.',
    status: 'idle',
    detail: 'Waiting for uploaded material.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
  {
    id: 'summary',
    name: 'Summary Agent',
    role: 'Creates concise university-level summaries and key takeaways using Gemini.',
    status: 'idle',
    detail: 'Waiting for extracted document content.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
  {
    id: 'simplification',
    name: 'Simplification Agent',
    role: 'Converts complex academic content into easy-English notes and key-term glossaries.',
    status: 'idle',
    detail: 'Waiting for extracted document content.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
  {
    id: 'accessibility',
    name: 'Accessibility Agent',
    role: 'Prepares dyslexia-friendly text layouts and multimodal image descriptions.',
    status: 'idle',
    detail: 'Waiting for simplified notes and extracted images.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
  {
    id: 'audio',
    name: 'Audio Agent',
    role: 'Generates an accessible narration script and synthesizes downloadable audio output.',
    status: 'idle',
    detail: 'Waiting for summary and simplified notes.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
  {
    id: 'verification',
    name: 'Verification Agent',
    role: 'Checks generated outputs for completeness, readability, and accessibility quality.',
    status: 'idle',
    detail: 'Waiting for all conversion stages to finish.',
    started_at: null,
    completed_at: null,
    duration_ms: null,
    error: null,
  },
];

const AGENT_ICONS: Record<string, typeof Bot> = {
  supervisor: Bot,
  document_reader: FileSearch,
  summary: FileText,
  simplification: Sparkles,
  accessibility: Eye,
  audio: Volume2,
  verification: ShieldCheck,
};

export function WorkspaceView({
  jobs,
  selectedJob,
  onSelectJobId,
  onReprocess,
  onNavigate,
  reprocessing,
}: WorkspaceViewProps) {
  const agents = selectedJob?.agents?.length === 7 ? selectedJob.agents : DEFAULT_SEVEN_AGENTS;
  const completedAgents = agents.filter((a) => a.status === 'completed').length;

  return (
    <div className="space-y-6">
      {/* Header & Job Selector */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            AI Workspace – Seven Cooperating Agents
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Live LangGraph multi-agent orchestration powered by Google Gemini.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {jobs.length > 0 && (
            <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
              <span>Material:</span>
              <select
                aria-label="Select uploaded material"
                value={selectedJob?.id ?? ''}
                onChange={(e) => onSelectJobId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 shadow-xs"
              >
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.filename} ({j.status})
                  </option>
                ))}
              </select>
            </label>
          )}

          {selectedJob ? (
            <>
              <button
                type="button"
                disabled={selectedJob.status === 'processing' || reprocessing}
                onClick={() => onReprocess(selectedJob.id, false)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:opacity-95 disabled:opacity-50"
              >
                {selectedJob.status === 'processing' ? (
                  <>
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Processing...
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    {selectedJob.status === 'uploaded'
                      ? 'Start Workflow'
                      : selectedJob.status === 'failed'
                        ? 'Retry Failed Stages'
                        : 'Resume / Verify'}
                  </>
                )}
              </button>

              {selectedJob.status !== 'uploaded' && (
                <button
                  type="button"
                  disabled={selectedJob.status === 'processing' || reprocessing}
                  onClick={() => onReprocess(selectedJob.id, true)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Full Re-run
                </button>
              )}

              <button
                type="button"
                onClick={() => onNavigate('results')}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 shadow-xs transition hover:bg-slate-50"
              >
                View Results
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => onNavigate('upload')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700"
            >
              Upload Material to Start
            </button>
          )}
        </div>
      </div>

      {/* Selected Job Summary Banner */}
      {selectedJob && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-base font-semibold text-slate-900">{selectedJob.filename}</h2>
                <StatusBadge status={selectedJob.status} />
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Stage: <span className="font-medium text-slate-800">{selectedJob.current_stage}</span>
                {selectedJob.document_stats.word_count > 0 && (
                  <>
                    {' '}
                    • {selectedJob.document_stats.word_count.toLocaleString()} words •{' '}
                    {selectedJob.document_stats.pages_or_slides}{' '}
                    {selectedJob.document_stats.unit_label} •{' '}
                    {selectedJob.document_stats.image_count} image(s)
                  </>
                )}
              </p>
            </div>
            <div className="text-xs font-semibold text-indigo-700">
              {completedAgents} / 7 Agents Completed
            </div>
          </div>

          {selectedJob.error && (
            <div
              role="alert"
              className="mt-3 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-semibold">Workflow stopped with an error:</p>
                <p>{selectedJob.error}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Seven Cooperating Agents Grid */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {agents.map((agent, index) => {
          const Icon = AGENT_ICONS[agent.id] ?? Bot;
          const isRunning = agent.status === 'running';
          return (
            <article
              key={agent.id}
              className={`flex flex-col justify-between rounded-xl border p-5 shadow-xs transition ${
                isRunning
                  ? 'border-purple-400 bg-purple-50/30 ring-1 ring-purple-200'
                  : agent.status === 'failed'
                    ? 'border-rose-200 bg-white'
                    : agent.status === 'completed'
                      ? 'border-emerald-200 bg-white'
                      : 'border-slate-200 bg-white'
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div
                      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                        isRunning
                          ? 'bg-purple-600 text-white'
                          : agent.status === 'completed'
                            ? 'bg-emerald-100 text-emerald-700'
                            : agent.status === 'failed'
                              ? 'bg-rose-100 text-rose-700'
                              : 'bg-indigo-50 text-indigo-700'
                      }`}
                    >
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div>
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                        Agent {index + 1} of 7
                      </span>
                      <h3 className="text-sm font-bold text-slate-900">{agent.name}</h3>
                    </div>
                  </div>
                  <StatusBadge status={agent.status} />
                </div>

                <p className="mt-3 text-xs leading-relaxed text-slate-600">{agent.role}</p>

                <div className="mt-4 rounded-lg border border-slate-100 bg-slate-50 p-3">
                  <p className="text-xs font-medium text-slate-800">{agent.detail}</p>
                  {agent.error && (
                    <p className="mt-1.5 text-xs font-medium text-rose-700">{agent.error}</p>
                  )}
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                <span>
                  {agent.duration_ms !== null
                    ? `Duration: ${(agent.duration_ms / 1000).toFixed(2)}s`
                    : agent.status === 'running'
                      ? 'Executing...'
                      : 'Awaiting execution'}
                </span>
                {agent.status === 'completed' && (
                  <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Verified
                  </span>
                )}
              </div>
            </article>
          );
        })}
      </div>

      {/* Live Execution Logs */}
      {selectedJob && selectedJob.logs.length > 0 && (
        <section
          aria-label="Workflow execution logs"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
        >
          <h2 className="text-sm font-semibold text-slate-900">Agent Activity Log</h2>
          <div className="mt-3 max-h-60 space-y-2 overflow-y-auto pr-1 font-mono text-xs">
            {selectedJob.logs.map((entry, idx) => (
              <div
                key={idx}
                className={`rounded-lg border px-3 py-2 ${
                  entry.level === 'error'
                    ? 'border-rose-200 bg-rose-50 text-rose-900'
                    : entry.level === 'warning'
                      ? 'border-amber-200 bg-amber-50 text-amber-900'
                      : 'border-slate-100 bg-slate-50 text-slate-700'
                }`}
              >
                <span className="text-slate-400">
                  {new Date(entry.timestamp).toLocaleTimeString()}{' '}
                </span>
                <span className="font-semibold text-indigo-700">[{entry.agent}]</span>{' '}
                <span>{entry.message}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
