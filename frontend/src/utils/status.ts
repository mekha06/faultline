export type StatusTone = 'good' | 'warn' | 'bad' | 'muted' | 'info';
export type StatusKey = 'running' | 'healthy' | 'unhealthy' | 'starting' | 'exited' | 'missing' | 'unknown' | 'not_configured' | string;
export interface StatusPresentation { key: StatusKey; label: string; tone: StatusTone }

const explicit: Record<string, StatusPresentation> = {
  running: { key: 'running', label: 'Running', tone: 'good' },
  healthy: { key: 'healthy', label: 'Healthy', tone: 'good' },
  succeeded: { key: 'succeeded', label: 'Succeeded', tone: 'good' },
  completed: { key: 'completed', label: 'Completed', tone: 'good' },
  investigated: { key: 'investigated', label: 'Investigated', tone: 'good' },
  approved: { key: 'approved', label: 'Approved', tone: 'good' },
  unhealthy: { key: 'unhealthy', label: 'Unhealthy', tone: 'bad' },
  exited: { key: 'exited', label: 'Exited', tone: 'bad' },
  stopped: { key: 'stopped', label: 'Stopped', tone: 'bad' },
  missing: { key: 'missing', label: 'Missing', tone: 'bad' },
  failed: { key: 'failed', label: 'Failed', tone: 'bad' },
  critical: { key: 'critical', label: 'Critical', tone: 'bad' },
  offline: { key: 'offline', label: 'Offline', tone: 'bad' },
  investigation_failed: { key: 'investigation_failed', label: 'Investigation Failed', tone: 'bad' },
  verification_failed: { key: 'verification_failed', label: 'Verification Failed', tone: 'bad' },
  rejected: { key: 'rejected', label: 'Rejected', tone: 'bad' },
  expired: { key: 'expired', label: 'Expired', tone: 'bad' },
  starting: { key: 'starting', label: 'Starting', tone: 'warn' },
  pending: { key: 'pending', label: 'Pending', tone: 'warn' },
  pending_approval: { key: 'pending_approval', label: 'Pending Approval', tone: 'warn' },
  queued: { key: 'queued', label: 'Queued', tone: 'warn' },
  investigating: { key: 'investigating', label: 'Investigating', tone: 'warn' },
  detected: { key: 'detected', label: 'Detected', tone: 'warn' },
  budget_exhausted: { key: 'budget_exhausted', label: 'Budget Exhausted', tone: 'warn' },
  insufficient_evidence: { key: 'insufficient_evidence', label: 'Insufficient Evidence', tone: 'warn' },
  executing: { key: 'executing', label: 'Executing', tone: 'warn' },
  verifying: { key: 'verifying', label: 'Verifying', tone: 'warn' },
  not_configured: { key: 'not_configured', label: 'Not Configured', tone: 'muted' },
  unknown: { key: 'unknown', label: 'Unknown', tone: 'muted' },
  unavailable: { key: 'unavailable', label: 'Unavailable', tone: 'muted' },
  created: { key: 'created', label: 'Created', tone: 'info' },
  paused: { key: 'paused', label: 'Paused', tone: 'warn' },
  restarting: { key: 'restarting', label: 'Restarting', tone: 'warn' },
  dead: { key: 'dead', label: 'Dead', tone: 'bad' },
  resolved: { key: 'resolved', label: 'Resolved', tone: 'muted' },
};

export function mapStatus(value: unknown): StatusPresentation {
  if (typeof value !== 'string' || !value.trim()) return explicit.unknown;
  const key = value.trim().toLowerCase().replace(/[\s-]+/g, '_');
  if (explicit[key]) return explicit[key];
  if (key.includes('not_configured')) return explicit.not_configured;
  return { key, label: key.split('_').map((part) => part ? part[0].toUpperCase() + part.slice(1) : '').join(' '), tone: 'muted' };
}
