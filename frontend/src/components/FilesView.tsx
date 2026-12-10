import { useState } from 'react';
import {
  Bot,
  FileCheck2,
  FileText,
  Play,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import type { JobRecord, NavTab } from '../types';
import { StatusBadge } from './StatusBadge';

interface FilesViewProps {
  jobs: JobRecord[];
  onSelectJob: (jobId: string, tab: NavTab) => void;
  onReprocess: (jobId: string) => void;
  onDelete: (jobId: string) => Promise<void>;
  onNavigateUpload: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function FilesView({
  jobs,
  onSelectJob,
  onReprocess,
  onDelete,
  onNavigateUpload,
}: FilesViewProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const handleConfirmDelete = async (jobId: string) => {
    setDeletingId(jobId);
    try {
      await onDelete(jobId);
    } finally {
      setDeletingId(null);
      setConfirmDeleteId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">My Files</h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage uploaded course documents, inspect processing status, or remove old materials.
          </p>
        </div>
        <button
          type="button"
          onClick={onNavigateUpload}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:opacity-95"
        >
          <UploadCloud className="h-4 w-4" aria-hidden="true" />
          Upload New Material
        </button>
      </div>

      {jobs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-xs">
          <FileText className="mx-auto h-10 w-10 text-indigo-500" aria-hidden="true" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">No files in your library</h2>
          <p className="mt-1 text-sm text-slate-600">
            Upload a PDF, PPTX, or DOCX file to begin generating accessible study materials.
          </p>
          <button
            type="button"
            onClick={onNavigateUpload}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700"
          >
            Go to Upload Materials
          </button>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th scope="col" className="px-5 py-3.5">
                    Document
                  </th>
                  <th scope="col" className="px-4 py-3.5">
                    Extracted Content
                  </th>
                  <th scope="col" className="px-4 py-3.5">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3.5">
                    Uploaded
                  </th>
                  <th scope="col" className="px-5 py-3.5 text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-slate-50/60">
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-xs font-bold uppercase text-indigo-700">
                          {job.file_type.replace('.', '')}
                        </span>
                        <div className="min-w-0">
                          <p className="max-w-xs truncate font-semibold text-slate-900">
                            {job.filename}
                          </p>
                          <p className="text-xs text-slate-500">{formatSize(job.file_size_bytes)}</p>
                        </div>
                      </div>
                    </td>

                    <td className="px-4 py-4 text-xs text-slate-600">
                      {job.document_stats.word_count > 0 ? (
                        <div>
                          <p className="font-medium text-slate-800">
                            {job.document_stats.word_count.toLocaleString()} words
                          </p>
                          <p>
                            {job.document_stats.pages_or_slides} {job.document_stats.unit_label} •{' '}
                            {job.document_stats.image_count} image(s)
                          </p>
                        </div>
                      ) : (
                        <span className="text-slate-400">Not extracted yet</span>
                      )}
                    </td>

                    <td className="px-4 py-4">
                      <StatusBadge status={job.status} />
                    </td>

                    <td className="px-4 py-4 text-xs text-slate-600">
                      {new Date(job.uploaded_at).toLocaleString()}
                    </td>

                    <td className="px-5 py-4 text-right">
                      <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => onSelectJob(job.id, 'workspace')}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          title="Inspect agents in AI Workspace"
                        >
                          <Bot className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
                          Agents
                        </button>

                        <button
                          type="button"
                          disabled={job.status === 'processing'}
                          onClick={() => onReprocess(job.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                          title="Run 7-agent pipeline"
                        >
                          <Play className="h-3.5 w-3.5 text-purple-600" aria-hidden="true" />
                          {job.status === 'uploaded' ? 'Process' : 'Re-run'}
                        </button>

                        <button
                          type="button"
                          onClick={() => onSelectJob(job.id, 'results')}
                          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                        >
                          <FileCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
                          Results
                        </button>

                        {confirmDeleteId === job.id ? (
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              disabled={deletingId === job.id}
                              onClick={() => handleConfirmDelete(job.id)}
                              className="rounded-lg bg-rose-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                            >
                              {deletingId === job.id ? 'Deleting...' : 'Confirm'}
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(null)}
                              className="rounded-lg border border-slate-200 px-2 py-1.5 text-xs text-slate-600 hover:bg-slate-100"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(job.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                            aria-label={`Delete ${job.filename}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Delete
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
