import { useEffect, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  FileText,
  Image as ImageIcon,
  Save,
  ShieldCheck,
  Sparkles,
  Volume2,
} from 'lucide-react';
import { getDownloadUrl, saveJobResults, updateJobApproval } from '../api';
import type { ImageDescriptionItem, JobRecord, NavTab } from '../types';
import { MarkdownBlock } from './MarkdownBlock';
import { StatusBadge } from './StatusBadge';

interface ResultsViewProps {
  jobs: JobRecord[];
  selectedJob: JobRecord | null;
  onSelectJobId: (id: string) => void;
  onJobUpdated: (job: JobRecord) => void;
  onNavigate: (tab: NavTab) => void;
}

type ResultTab = 'summary' | 'simplified' | 'dyslexia' | 'images' | 'audio' | 'verification';

export function ResultsView({
  jobs,
  selectedJob,
  onSelectJobId,
  onJobUpdated,
  onNavigate,
}: ResultsViewProps) {
  const [activeTab, setActiveTab] = useState<ResultTab>('summary');
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [updatingApproval, setUpdatingApproval] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  // Editable draft state
  const [draftSummary, setDraftSummary] = useState('');
  const [draftSimplified, setDraftSimplified] = useState('');
  const [draftDyslexia, setDraftDyslexia] = useState('');
  const [draftAudioScript, setDraftAudioScript] = useState('');
  const [draftImages, setDraftImages] = useState<ImageDescriptionItem[]>([]);

  // Dyslexia reader comfort controls
  const [fontSize, setFontSize] = useState(17);
  const [lineHeight, setLineHeight] = useState(1.85);
  const [creamPaper, setCreamPaper] = useState(true);

  useEffect(() => {
    if (!selectedJob) return;
    setDraftSummary(selectedJob.results.summary || '');
    setDraftSimplified(selectedJob.results.simplified_notes || '');
    setDraftDyslexia(selectedJob.results.dyslexia_friendly_text || '');
    setDraftAudioScript(selectedJob.results.audio_script || '');
    setDraftImages(selectedJob.results.image_descriptions || []);
    setEditing(false);
    setSaveMessage(null);
    setSaveError(null);
  }, [selectedJob?.id, selectedJob?.results.edited_at, selectedJob?.status]);

  if (!selectedJob) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-xs">
        <FileText className="mx-auto h-10 w-10 text-indigo-500" aria-hidden="true" />
        <h1 className="mt-3 text-lg font-bold text-slate-900">No Material Selected</h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload and process a PDF, PPTX, or DOCX file first to review, edit, and download its accessible outputs.
        </p>
        <button
          type="button"
          onClick={() => onNavigate('upload')}
          className="mt-5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Upload Material
        </button>
      </div>
    );
  }

  const handleSaveEdits = async () => {
    setSaving(true);
    setSaveMessage(null);
    setSaveError(null);
    try {
      const updated = await saveJobResults(selectedJob.id, {
        summary: draftSummary,
        simplified_notes: draftSimplified,
        dyslexia_friendly_text: draftDyslexia,
        audio_script: draftAudioScript,
        image_descriptions: draftImages,
      });
      onJobUpdated(updated);
      setEditing(false);
      setSaveMessage('Your edits were saved to the backend.');
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Failed to save edits.');
    } finally {
      setSaving(false);
    }
  };

  const updateImageField = (
    idx: number,
    field: 'alt_text' | 'detailed_description',
    value: string
  ) => {
    setDraftImages((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, [field]: value } : item))
    );
  };

  const handleApprovalChange = async (
    status: 'pending' | 'approved' | 'needs_revision'
  ) => {
    if (!selectedJob) return;
    setUpdatingApproval(true);
    setSaveError(null);
    setSaveMessage(null);
    try {
      const updated = await updateJobApproval(selectedJob.id, status);
      onJobUpdated(updated);
      setSaveMessage(`Verification approval status updated to '${status}'.`);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Failed to update approval status.');
    } finally {
      setUpdatingApproval(false);
    }
  };

  const tabs: { id: ResultTab; label: string; icon: typeof FileText }[] = [
    { id: 'summary', label: 'Summary', icon: BookOpen },
    { id: 'simplified', label: 'Easy English', icon: Sparkles },
    { id: 'dyslexia', label: 'Dyslexia-Friendly', icon: Eye },
    { id: 'images', label: `Images (${draftImages.length})`, icon: ImageIcon },
    { id: 'audio', label: 'Audio', icon: Volume2 },
    { id: 'verification', label: 'Verification & Source', icon: ShieldCheck },
  ];

  const verification = selectedJob.results.verification;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Accessible Learning Results
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Review, edit, listen to, and download accessible study formats generated from your uploaded material.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {jobs.length > 0 && (
            <select
              aria-label="Select document results"
              value={selectedJob.id}
              onChange={(e) => onSelectJobId(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 shadow-xs"
            >
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.filename} ({j.status})
                </option>
              ))}
            </select>
          )}

          <a
            href={getDownloadUrl(selectedJob.id, 'all')}
            download
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:opacity-95"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Download Full Pack (.md)
          </a>
        </div>
      </div>

      {/* Document Status Header Card */}
      <div className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-base font-semibold text-slate-900">{selectedJob.filename}</h2>
            <StatusBadge status={selectedJob.status} />
            {verification && (
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 border border-indigo-200">
                Verification Score: {verification.score}%
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500">
            {selectedJob.document_stats.word_count.toLocaleString()} words •{' '}
            {selectedJob.document_stats.pages_or_slides} {selectedJob.document_stats.unit_label} •{' '}
            {selectedJob.document_stats.image_count} image(s)
            {selectedJob.results.edited_at && (
              <> • Edited {new Date(selectedJob.results.edited_at).toLocaleString()}</>
            )}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!editing ? (
            <button
              type="button"
              onClick={() => {
                setEditing(true);
                setSaveMessage(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
            >
              <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
              Edit Results
            </button>
          ) : (
            <>
              <button
                type="button"
                disabled={saving}
                onClick={handleSaveEdits}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
                {saving ? 'Saving...' : 'Save Changes'}
              </button>
              <button
                type="button"
                onClick={() => setEditing(false)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
            </>
          )}
        </div>
      </div>

      {saveMessage && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          <span>{saveMessage}</span>
        </div>
      )}

      {saveError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900"
        >
          <AlertCircle className="h-4 w-4 text-rose-600" aria-hidden="true" />
          <span>{saveError}</span>
        </div>
      )}

      {selectedJob.error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
          <div>
            <p className="font-semibold">Some AI outputs are unavailable because processing encountered an error:</p>
            <p className="mt-0.5">{selectedJob.error}</p>
          </div>
        </div>
      )}

      {/* Result Tabs */}
      <div className="border-b border-slate-200">
        <div role="tablist" aria-label="Accessible output formats" className="flex flex-wrap gap-1">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'border-indigo-600 text-indigo-700'
                    : 'border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900'
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab Content Panel */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        {/* SUMMARY TAB */}
        {activeTab === 'summary' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">Academic Summary</h3>
              <a
                href={getDownloadUrl(selectedJob.id, 'summary')}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Download Summary
              </a>
            </div>
            {editing ? (
              <textarea
                aria-label="Edit academic summary"
                rows={14}
                value={draftSummary}
                onChange={(e) => setDraftSummary(e.target.value)}
                className="w-full rounded-xl border border-slate-300 p-4 font-mono text-sm text-slate-900 focus:border-indigo-500"
              />
            ) : draftSummary ? (
              <MarkdownBlock content={draftSummary} />
            ) : (
              <p className="text-sm text-slate-500">
                No summary has been generated yet. Check AI Workspace for workflow status.
              </p>
            )}
          </div>
        )}

        {/* SIMPLIFIED NOTES TAB */}
        {activeTab === 'simplified' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">
                Easy-English Study Notes & Glossary
              </h3>
              <a
                href={getDownloadUrl(selectedJob.id, 'simplified')}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Download Easy English
              </a>
            </div>
            {editing ? (
              <textarea
                aria-label="Edit simplified notes"
                rows={16}
                value={draftSimplified}
                onChange={(e) => setDraftSimplified(e.target.value)}
                className="w-full rounded-xl border border-slate-300 p-4 font-mono text-sm text-slate-900 focus:border-indigo-500"
              />
            ) : draftSimplified ? (
              <MarkdownBlock content={draftSimplified} />
            ) : (
              <p className="text-sm text-slate-500">
                No easy-English notes have been generated yet.
              </p>
            )}
          </div>
        )}

        {/* DYSLEXIA-FRIENDLY TAB */}
        {activeTab === 'dyslexia' && (
          <div className="space-y-4">
            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
              <h3 className="text-base font-semibold text-slate-900">
                Dyslexia-Friendly Reading Edition
              </h3>
              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-1.5 text-xs text-slate-700">
                  <span>Size:</span>
                  <input
                    type="range"
                    min={14}
                    max={24}
                    value={fontSize}
                    onChange={(e) => setFontSize(Number(e.target.value))}
                  />
                  <span className="w-8 font-semibold">{fontSize}px</span>
                </label>

                <label className="flex items-center gap-1.5 text-xs text-slate-700">
                  <span>Spacing:</span>
                  <select
                    value={lineHeight}
                    onChange={(e) => setLineHeight(Number(e.target.value))}
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    <option value={1.6}>1.6x</option>
                    <option value={1.85}>1.85x</option>
                    <option value={2.1}>2.1x</option>
                  </select>
                </label>

                <button
                  type="button"
                  onClick={() => setCreamPaper((v) => !v)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium ${
                    creamPaper
                      ? 'border-amber-300 bg-amber-50 text-amber-900'
                      : 'border-slate-300 bg-white text-slate-700'
                  }`}
                >
                  {creamPaper ? 'Warm Tint: On' : 'Warm Tint: Off'}
                </button>

                <a
                  href={getDownloadUrl(selectedJob.id, 'dyslexia')}
                  download
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Download
                </a>
              </div>
            </div>

            {editing ? (
              <textarea
                aria-label="Edit dyslexia-friendly text"
                rows={16}
                value={draftDyslexia}
                onChange={(e) => setDraftDyslexia(e.target.value)}
                className="w-full rounded-xl border border-slate-300 p-4 font-mono text-sm text-slate-900 focus:border-indigo-500"
              />
            ) : draftDyslexia ? (
              <div
                className={`rounded-xl border p-6 ${
                  creamPaper
                    ? 'border-amber-200 bg-[#FDF8EC] text-slate-900'
                    : 'border-slate-200 bg-white text-slate-900'
                }`}
              >
                <MarkdownBlock
                  content={draftDyslexia}
                  className="dyslexia-prose max-w-3xl"
                  style={{ fontSize: `${fontSize}px`, lineHeight }}
                />
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                No dyslexia-friendly edition has been generated yet.
              </p>
            )}

            {selectedJob.results.accessibility_recommendations?.length > 0 && (
              <div className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-indigo-800">
                  Accessibility Agent Recommendations
                </p>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-700">
                  {selectedJob.results.accessibility_recommendations.map((rec, i) => (
                    <li key={i}>{rec}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* IMAGE DESCRIPTIONS TAB */}
        {activeTab === 'images' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">
                Extracted Images & Alt-Text Descriptions
              </h3>
              <a
                href={getDownloadUrl(selectedJob.id, 'images')}
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Download Descriptions
              </a>
            </div>

            {draftImages.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-6 text-sm text-slate-600">
                No embedded images were found in this document. When a PDF, PPTX, or DOCX contains figures or diagrams, the Document Reader Agent extracts them and the Accessibility Agent generates alt text here.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                {draftImages.map((img, idx) => (
                  <div
                    key={img.image_id}
                    className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-3"
                  >
                    <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
                      <span>
                        Figure {idx + 1} ({img.location})
                      </span>
                      <span className="rounded bg-white px-2 py-0.5 text-[11px] border border-slate-200">
                        {img.status}
                      </span>
                    </div>

                    <div className="flex h-48 items-center justify-center overflow-hidden rounded-lg border border-slate-200 bg-white p-2">
                      <img
                        src={img.url}
                        alt={img.alt_text || `Extracted figure from ${img.location}`}
                        className="max-h-full max-w-full object-contain"
                      />
                    </div>

                    {img.error && (
                      <p className="text-xs font-medium text-rose-700">{img.error}</p>
                    )}

                    {editing ? (
                      <div className="space-y-2">
                        <label className="block text-xs font-semibold text-slate-700">
                          Alt Text
                          <input
                            type="text"
                            value={img.alt_text}
                            onChange={(e) => updateImageField(idx, 'alt_text', e.target.value)}
                            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900"
                          />
                        </label>
                        <label className="block text-xs font-semibold text-slate-700">
                          Detailed Description
                          <textarea
                            rows={4}
                            value={img.detailed_description}
                            onChange={(e) =>
                              updateImageField(idx, 'detailed_description', e.target.value)
                            }
                            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900"
                          />
                        </label>
                      </div>
                    ) : (
                      <div className="space-y-2 text-xs text-slate-700">
                        <div>
                          <span className="font-semibold text-slate-900">Alt Text: </span>
                          <span>{img.alt_text || 'Not described yet.'}</span>
                        </div>
                        <div>
                          <span className="font-semibold text-slate-900">Description: </span>
                          <p className="mt-0.5 leading-relaxed">
                            {img.detailed_description || 'Pending description.'}
                          </p>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* AUDIO OUTPUT TAB */}
        {activeTab === 'audio' && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-base font-semibold text-slate-900">
                Accessible Audio Narration
              </h3>
              <div className="flex flex-wrap gap-2">
                {selectedJob.results.audio_status === 'ready' && selectedJob.results.audio_url && (
                  <a
                    href={`${selectedJob.results.audio_url}?download=true`}
                    download
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Download Audio
                  </a>
                )}
                <a
                  href={getDownloadUrl(selectedJob.id, 'audio_script')}
                  download
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Download Script (.txt)
                </a>
              </div>
            </div>

            {selectedJob.results.audio_status === 'ready' && selectedJob.results.audio_url ? (
              <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4">
                <p className="mb-2 text-xs font-semibold text-indigo-900">
                  Playable Audio Study Guide ({selectedJob.results.audio_filename})
                </p>
                <audio controls className="w-full" src={selectedJob.results.audio_url}>
                  Your browser does not support audio playback.
                </audio>
              </div>
            ) : selectedJob.results.audio_status === 'error' ? (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Audio synthesis did not complete:</p>
                  <p className="mt-0.5">{selectedJob.results.audio_error}</p>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">Audio has not been generated yet.</p>
            )}

            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Narration Script
              </h4>
              {editing ? (
                <textarea
                  aria-label="Edit audio narration script"
                  rows={12}
                  value={draftAudioScript}
                  onChange={(e) => setDraftAudioScript(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 p-4 font-mono text-sm text-slate-900 focus:border-indigo-500"
                />
              ) : draftAudioScript ? (
                <div className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
                  {draftAudioScript}
                </div>
              ) : (
                <p className="text-sm text-slate-500">No narration script available yet.</p>
              )}
            </div>
          </div>
        )}

        {/* VERIFICATION & SOURCE TAB */}
        {activeTab === 'verification' && (
          <div className="space-y-6">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Verification Agent Quality Report
              </h3>
              {verification ? (
                <div className="mt-3 space-y-4">
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900">
                        Overall Status: {verification.overall_status.toUpperCase()}
                      </span>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-lg bg-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-800">
                          Review: {verification.approval_status}
                        </span>
                        <span className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-bold text-white">
                          Score: {verification.score}%
                        </span>
                      </div>
                    </div>
                    <p className="mt-2 text-sm text-slate-700">{verification.summary}</p>

                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-200 pt-3">
                      <span className="text-xs font-semibold text-slate-700">Approval Status:</span>
                      <button
                        type="button"
                        disabled={updatingApproval}
                        onClick={() => handleApprovalChange('approved')}
                        className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                          verification.approval_status === 'approved'
                            ? 'bg-emerald-600 text-white'
                            : 'border border-emerald-300 bg-white text-emerald-700 hover:bg-emerald-50'
                        }`}
                      >
                        Approve Pack
                      </button>
                      <button
                        type="button"
                        disabled={updatingApproval}
                        onClick={() => handleApprovalChange('needs_revision')}
                        className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                          verification.approval_status === 'needs_revision'
                            ? 'bg-amber-600 text-white'
                            : 'border border-amber-300 bg-white text-amber-800 hover:bg-amber-50'
                        }`}
                      >
                        Needs Revision
                      </button>
                      <button
                        type="button"
                        disabled={updatingApproval}
                        onClick={() => handleApprovalChange('pending')}
                        className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                          verification.approval_status === 'pending'
                            ? 'bg-slate-700 text-white'
                            : 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-100'
                        }`}
                      >
                        Pending
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    {verification.checks.map((check, i) => (
                      <div
                        key={i}
                        className={`flex items-start gap-2.5 rounded-xl border p-3 text-xs ${
                          check.passed
                            ? 'border-emerald-200 bg-emerald-50/50 text-emerald-950'
                            : 'border-rose-200 bg-rose-50/50 text-rose-950'
                        }`}
                      >
                        {check.passed ? (
                          <CheckCircle2
                            className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                            aria-hidden="true"
                          />
                        ) : (
                          <AlertCircle
                            className="mt-0.5 h-4 w-4 shrink-0 text-rose-600"
                            aria-hidden="true"
                          />
                        )}
                        <div>
                          <p className="font-semibold">{check.name}</p>
                          <p className="mt-0.5 text-slate-700">{check.message}</p>
                        </div>
                      </div>
                    ))}
                  </div>

                  {verification.recommendations.length > 0 && (
                    <div className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-4">
                      <p className="text-xs font-semibold uppercase tracking-wider text-indigo-800">
                        Recommendations
                      </p>
                      <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-700">
                        {verification.recommendations.map((rec, i) => (
                          <li key={i}>{rec}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : (
                <p className="mt-2 text-sm text-slate-500">
                  Verification report has not run yet.
                </p>
              )}
            </div>

            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Extracted Source Text ({selectedJob.document_stats.word_count.toLocaleString()} words)
              </h3>
              <pre className="mt-2 max-h-96 overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-700">
                {selectedJob.results.extracted_text || 'No source text extracted yet.'}
              </pre>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
