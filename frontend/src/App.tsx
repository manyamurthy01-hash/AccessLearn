import { useCallback, useEffect, useMemo, useState } from 'react';
import { Menu } from 'lucide-react';
import {
  deleteJob,
  fetchHealth,
  fetchJob,
  fetchJobs,
  processJob,
} from './api';
import { DashboardView } from './components/DashboardView';
import { ChatView } from './components/ChatView';
import { FilesView } from './components/FilesView';
import { HelpView } from './components/HelpView';
import { ResultsView } from './components/ResultsView';
import { SettingsView } from './components/SettingsView';
import { Sidebar } from './components/Sidebar';
import { UploadView } from './components/UploadView';
import { WorkspaceView } from './components/WorkspaceView';
import type { HealthResponse, JobRecord, NavTab } from './types';

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const [mobileOpen, setMobileOpen] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [reprocessing, setReprocessing] = useState(false);

  const refreshHealth = useCallback(async () => {
    try {
      const h = await fetchHealth();
      setHealth(h);
      setHealthError(null);
    } catch (err) {
      setHealth(null);
      setHealthError(err instanceof Error ? err.message : 'Unable to reach backend');
    }
  }, []);

  const refreshJobs = useCallback(async () => {
    try {
      const list = await fetchJobs();
      setJobs(list);
      setSelectedJobId((prev) => {
        if (prev && list.some((j) => j.id === prev)) return prev;
        return list[0]?.id ?? null;
      });
    } catch (err) {
      if (err instanceof Error && err.message.toLowerCase().includes('postgresql')) {
        setHealthError(err.message);
      }
    }
  }, []);

  useEffect(() => {
    refreshHealth();
    refreshJobs();
  }, [refreshHealth, refreshJobs]);

  const selectedJob = useMemo(
    () => jobs.find((j) => j.id === selectedJobId) ?? null,
    [jobs, selectedJobId]
  );

  // Live poll while any job (especially selectedJob) is processing
  const hasProcessingJob = useMemo(
    () => jobs.some((j) => j.status === 'processing'),
    [jobs]
  );

  useEffect(() => {
    if (!hasProcessingJob) return;
    const timer = window.setInterval(async () => {
      try {
        if (selectedJobId) {
          const latest = await fetchJob(selectedJobId);
          setJobs((prev) =>
            prev.map((j) => (j.id === latest.id ? latest : j))
          );
        }
        const all = await fetchJobs();
        setJobs(all);
      } catch {
        // Ignore transient poll errors
      }
    }, 1500);

    return () => window.clearInterval(timer);
  }, [hasProcessingJob, selectedJobId]);

  const handleUploaded = (job: JobRecord, autoProcessed: boolean) => {
    setJobs((prev) => [job, ...prev.filter((j) => j.id !== job.id)]);
    setSelectedJobId(job.id);
    setActiveTab(autoProcessed ? 'workspace' : 'files');
  };

  const handleSelectJobAndNavigate = (jobId: string, tab: NavTab) => {
    setSelectedJobId(jobId);
    setActiveTab(tab);
  };

  const handleReprocess = async (jobId: string, forceAll = false) => {
    setReprocessing(true);
    try {
      const updated = await processJob(jobId, forceAll);
      setJobs((prev) => prev.map((j) => (j.id === updated.id ? updated : j)));
      setSelectedJobId(updated.id);
      setActiveTab('workspace');
    } finally {
      setReprocessing(false);
    }
  };

  const handleDeleteJob = async (jobId: string) => {
    await deleteJob(jobId);
    setJobs((prev) => {
      const next = prev.filter((j) => j.id !== jobId);
      if (selectedJobId === jobId) {
        setSelectedJobId(next[0]?.id ?? null);
      }
      return next;
    });
  };

  const handleJobUpdated = (updated: JobRecord) => {
    setJobs((prev) => prev.map((j) => (j.id === updated.id ? updated : j)));
  };

  return (
    <div className="flex min-h-screen bg-white text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-indigo-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>

      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        geminiConfigured={health ? health.gemini_configured : null}
        databaseConnected={health ? health.database_connected : null}
      />

      <div className="flex min-w-0 flex-1 flex-col bg-white">
        {/* Top Mobile Bar */}
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
            aria-label="Open navigation menu"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
            Menu
          </button>
          <span className="text-sm font-bold text-navy-900">AccessLearn</span>
        </header>

        <main id="main-content" className="flex-1 bg-white px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
          <div className="mx-auto max-w-6xl">
            {activeTab === 'dashboard' && (
              <DashboardView
                health={health}
                healthError={healthError}
                jobs={jobs}
                onNavigate={setActiveTab}
                onSelectJob={handleSelectJobAndNavigate}
              />
            )}

            {activeTab === 'upload' && <UploadView onUploaded={handleUploaded} />}

            {activeTab === 'workspace' && (
              <WorkspaceView
                jobs={jobs}
                selectedJob={selectedJob}
                onSelectJobId={setSelectedJobId}
                onReprocess={handleReprocess}
                onNavigate={setActiveTab}
                reprocessing={reprocessing}
              />
            )}

            {activeTab === 'files' && (
              <FilesView
                jobs={jobs}
                onSelectJob={handleSelectJobAndNavigate}
                onReprocess={handleReprocess}
                onDelete={handleDeleteJob}
                onNavigateUpload={() => setActiveTab('upload')}
              />
            )}

            {activeTab === 'results' && (
              <ResultsView
                jobs={jobs}
                selectedJob={selectedJob}
                onSelectJobId={setSelectedJobId}
                onJobUpdated={handleJobUpdated}
                onNavigate={setActiveTab}
              />
            )}

            {activeTab === 'settings' && (
              <SettingsView health={health} onSettingsUpdated={refreshHealth} />
            )}

            {activeTab === 'chat' && <ChatView />}

            {activeTab === 'help' && <HelpView />}
          </div>
        </main>
      </div>
    </div>
  );
}

export default App;
