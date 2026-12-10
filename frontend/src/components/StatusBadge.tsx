import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Loader2,
  MinusCircle,
  PauseCircle,
} from 'lucide-react';
import type { AgentStatusValue, JobStatusValue } from '../types';

type AnyStatus = AgentStatusValue | JobStatusValue;

const STATUS_CONFIG: Record<
  AnyStatus,
  { label: string; classes: string; icon: typeof Clock; spin?: boolean }
> = {
  idle: {
    label: 'Idle',
    classes: 'bg-slate-100 text-slate-700 border-slate-200',
    icon: PauseCircle,
  },
  uploaded: {
    label: 'Uploaded',
    classes: 'bg-blue-50 text-blue-700 border-blue-200',
    icon: Clock,
  },
  queued: {
    label: 'Queued',
    classes: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    icon: Clock,
  },
  running: {
    label: 'Running',
    classes: 'bg-purple-50 text-purple-700 border-purple-200',
    icon: Loader2,
    spin: true,
  },
  processing: {
    label: 'Processing',
    classes: 'bg-purple-50 text-purple-700 border-purple-200',
    icon: Loader2,
    spin: true,
  },
  completed: {
    label: 'Completed',
    classes: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    icon: CheckCircle2,
  },
  failed: {
    label: 'Failed',
    classes: 'bg-rose-50 text-rose-700 border-rose-200',
    icon: AlertCircle,
  },
  skipped: {
    label: 'Skipped',
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    icon: MinusCircle,
  },
};

export function StatusBadge({ status }: { status: AnyStatus }) {
  const cfg = STATUS_CONFIG[status] ?? STATUS_CONFIG.idle;
  const Icon = cfg.icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.classes}`}
    >
      <Icon className={`h-3.5 w-3.5 ${cfg.spin ? 'animate-spin' : ''}`} aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
