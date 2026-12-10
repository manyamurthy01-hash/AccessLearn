import {
  Bot,
  FileCheck2,
  FolderOpen,
  GraduationCap,
  HelpCircle,
  LayoutDashboard,
  MessageCircle,
  Settings,
  UploadCloud,
  X,
} from 'lucide-react';
import type { NavTab } from '../types';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  geminiConfigured: boolean | null;
  databaseConnected: boolean | null;
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Upload Materials', icon: UploadCloud },
  { id: 'workspace', label: 'AI Workspace', icon: Bot },
  { id: 'chat', label: 'AI Chat', icon: MessageCircle },
  { id: 'files', label: 'My Files', icon: FolderOpen },
  { id: 'results', label: 'Results', icon: FileCheck2 },
  { id: 'settings', label: 'Settings', icon: Settings },
  { id: 'help', label: 'Help & Support', icon: HelpCircle },
];

export function Sidebar({
  activeTab,
  onSelectTab,
  mobileOpen,
  onCloseMobile,
  geminiConfigured,
  databaseConnected,
}: SidebarProps) {
  const handleSelect = (tab: NavTab) => {
    onSelectTab(tab);
    onCloseMobile();
  };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-navy-900 text-slate-100 transition-transform duration-200 ease-in-out lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-label="Primary Sidebar"
      >
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-white/10 bg-navy-950 px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 shadow-sm">
              <GraduationCap className="h-5 w-5 text-white" aria-hidden="true" />
            </div>
            <div>
              <span className="block text-base font-bold tracking-tight text-white">
                AccessLearn
              </span>
              <span className="block text-[11px] font-medium text-indigo-200/80">
                University Accessibility AI
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-300 hover:bg-white/10 hover:text-white lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav aria-label="Main navigation" className="flex-1 space-y-1 overflow-y-auto px-3 py-5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleSelect(item.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`group flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-left text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-gradient-to-r from-blue-600 to-purple-600 text-white shadow-sm'
                    : 'text-slate-200 hover:bg-navy-800 hover:text-white'
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive ? 'text-white' : 'text-indigo-300 group-hover:text-white'
                  }`}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Bottom Status Footer */}
        <div className="border-t border-white/10 p-4">
          <div className="space-y-2 rounded-xl border border-white/10 bg-navy-950/70 p-3">
            <div className="flex items-center justify-between text-xs font-medium text-slate-200">
              <span>PostgreSQL DB</span>
              <span
                className={`inline-flex items-center gap-1.5 ${
                  databaseConnected === true
                    ? 'text-emerald-300'
                    : databaseConnected === false
                      ? 'text-rose-300'
                      : 'text-slate-400'
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    databaseConnected === true
                      ? 'bg-emerald-400'
                      : databaseConnected === false
                        ? 'bg-rose-400'
                        : 'bg-slate-400'
                  }`}
                />
                {databaseConnected === true
                  ? 'Connected'
                  : databaseConnected === false
                    ? 'Disconnected'
                    : 'Checking'}
              </span>
            </div>

            <div className="flex items-center justify-between text-xs font-medium text-slate-200">
              <span>Gemini AI Engine</span>
              <span
                className={`inline-flex items-center gap-1.5 ${
                  geminiConfigured === true
                    ? 'text-emerald-300'
                    : geminiConfigured === false
                      ? 'text-amber-300'
                      : 'text-slate-400'
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    geminiConfigured === true
                      ? 'bg-emerald-400'
                      : geminiConfigured === false
                        ? 'bg-amber-400'
                        : 'bg-slate-400'
                  }`}
                />
                {geminiConfigured === true
                  ? 'Ready'
                  : geminiConfigured === false
                    ? 'Key Needed'
                    : 'Checking'}
              </span>
            </div>
            <p className="pt-0.5 text-[11px] leading-relaxed text-slate-300/80">
              7-Agent LangGraph Pipeline
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
