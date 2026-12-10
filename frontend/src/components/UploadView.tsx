import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Loader2,
  UploadCloud,
} from 'lucide-react';
import { uploadMaterial } from '../api';
import type { JobRecord } from '../types';

interface UploadViewProps {
  onUploaded: (job: JobRecord, autoProcessed: boolean) => void;
}

const ACCEPTED_EXTENSIONS = ['.pdf', '.pptx', '.docx'];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function UploadView({ onUploaded }: UploadViewProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [autoProcess, setAutoProcess] = useState(true);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const validateAndSelect = (file: File | undefined | null) => {
    setError(null);
    if (!file) return;
    const lower = file.name.toLowerCase();
    const valid = ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!valid) {
      setSelectedFile(null);
      setError('Unsupported file format. Please choose a PDF (.pdf), PowerPoint (.pptx), or Word (.docx) file.');
      return;
    }
    if (file.size === 0) {
      setSelectedFile(null);
      setError('The selected file is empty (0 bytes).');
      return;
    }
    if (file.size > 25 * 1024 * 1024) {
      setSelectedFile(null);
      setError('File size exceeds the 25 MB upload limit.');
      return;
    }
    setSelectedFile(file);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    validateAndSelect(e.dataTransfer.files?.[0]);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please select a PDF, PPTX, or DOCX file first.');
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const job = await uploadMaterial(selectedFile, autoProcess);
      setSelectedFile(null);
      onUploaded(job, autoProcess);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Upload Learning Materials
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload university lecture slides, reading packets, or assignments in PDF, PPTX, or DOCX format.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-6"
      >
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`rounded-xl border-2 border-dashed p-8 text-center transition ${
            dragActive
              ? 'border-indigo-500 bg-indigo-50/60'
              : 'border-slate-300 bg-slate-50/50 hover:border-indigo-400'
          }`}
        >
          <input
            ref={fileInputRef}
            id="material-file-input"
            type="file"
            accept=".pdf,.pptx,.docx"
            className="sr-only"
            onChange={(e) => validateAndSelect(e.target.files?.[0])}
          />

          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700">
            <UploadCloud className="h-6 w-6" aria-hidden="true" />
          </div>

          <p className="mt-4 text-sm font-semibold text-slate-900">
            Drag and drop your course file here
          </p>
          <p className="mt-1 text-xs text-slate-600">
            Supported formats: PDF, PPTX, DOCX (up to 25 MB)
          </p>

          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="mt-4 inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 shadow-xs transition hover:bg-slate-50"
          >
            Browse Files
          </button>
        </div>

        {selectedFile && (
          <div className="flex items-center justify-between rounded-xl border border-indigo-200 bg-indigo-50/50 px-4 py-3">
            <div className="flex items-center gap-3 min-w-0">
              <FileText className="h-5 w-5 shrink-0 text-indigo-600" aria-hidden="true" />
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-900">{selectedFile.name}</p>
                <p className="text-xs text-slate-600">{formatBytes(selectedFile.size)}</p>
              </div>
            </div>
            <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" aria-hidden="true" />
          </div>
        )}

        <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
          <input
            id="auto-process-toggle"
            type="checkbox"
            checked={autoProcess}
            onChange={(e) => setAutoProcess(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          <label htmlFor="auto-process-toggle" className="text-sm text-slate-700 cursor-pointer">
            <span className="font-semibold text-slate-900">
              Start 7-agent accessibility workflow immediately
            </span>
            <span className="block text-xs text-slate-600 mt-0.5">
              Uncheck if you only want to save the file to My Files and process it later.
            </span>
          </label>
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <div className="flex items-center justify-end gap-3">
          <button
            type="submit"
            disabled={!selectedFile || uploading}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Uploading...
              </>
            ) : autoProcess ? (
              'Upload & Launch AI Agents'
            ) : (
              'Upload to My Files'
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
