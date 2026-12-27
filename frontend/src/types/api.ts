export type Severity = 'critical' | 'high' | 'medium' | 'low';
export type IncidentStatus = 'detected' | 'investigating' | 'investigated' | 'investigation_failed' | 'resolved';
export type InvestigationStatus = 'pending' | 'queued' | 'running' | 'investigating' | 'completed' | 'budget_exhausted' | 'insufficient_evidence' | 'failed' | 'investigation_failed';
export type RemediationStatus = 'pending_approval' | 'approved' | 'rejected' | 'executing' | 'verifying' | 'succeeded' | 'failed' | 'verification_failed' | 'expired';

export interface HealthResponse { success: boolean; backend: string; engine: { available: boolean }; timestamp: string }
export interface ContainerRecord {
  service: string;
  status: string;
  health: string;
  restart_count: number | null;
  oom_killed: boolean;
}
export interface InfrastructureResponse {
  source: string; project: string; timestamp: string; total_containers: number; running: number; not_running: number;
  healthy: number; unhealthy: number; starting: number; health_not_configured: number; health_unknown: number;
  containers_with_restarts: number; oom_killed: number; inspection_failures: number; missing_services: string[];
  overall_status?: string; issues: Array<{ service?: string; services?: string[]; issues: string[] }>; containers: ContainerRecord[];
}
export interface MonitorStatus {
  running: boolean; cycle: number; active_incidents: number; anomalies: number; last_scan: string | null;
  last_error: string | null; remediation_enabled: boolean;
  recovery_warnings?: Array<{ code: string; message: string; [key: string]: unknown }>;
}
export interface DetectionSignal {
  rule: string; service: string; severity: Severity; source: string; description: string; observed_value?: unknown;
  threshold?: unknown; detected_at: string;
}
export interface Incident {
  incident_id: string; fingerprint: string; service: string; title: string; severity: Severity; status: IncidentStatus;
  detected_at: string; resolved_at: string | null; signal: DetectionSignal; investigation_id: string | null;
  investigation_report: string | null; investigation_status: string | null; remediation_id: string | null;
  remediation_action: string | null; remediation_status: RemediationStatus | string | null; remediation_error: string | null;
}
export interface Evidence { evidence_id?: string; source?: string; tool?: string; success?: boolean; error?: string | null; data?: unknown; [key: string]: unknown }
export interface Investigation {
  investigation_id: string; status: InvestigationStatus; query: string; created_at: string; started_at?: string | null;
  completed_at?: string | null; report?: string | null; final_report?: string | null; evidence: Evidence[]; error?: string | null;
  model_rounds?: number | null; tool_calls?: number | null; termination_reason?: string | null; [key: string]: unknown;
}
export interface Remediation {
  remediation_id: string; incident_id: string; investigation_id: string | null; service: string;
  action: 'start_service' | 'restart_service' | 'clear_injected_fault'; reason: string; severity: Severity;
  status: RemediationStatus; created_at: string; approved_by?: string | null; approved_at?: string | null;
  rejected_by?: string | null; rejected_at?: string | null; rejection_reason?: string | null;
  execution_started_at?: string | null; execution_completed_at?: string | null;
  execution_result?: { success?: boolean; command?: string[]; return_code?: number; duration_seconds?: number; stdout?: string; stderr?: string; message?: string; outcome_uncertain?: boolean } | null;
  verification_result?: { success?: boolean; message?: string; attempts?: number; checks?: unknown[]; [key: string]: unknown } | null;
  completed_at?: string | null; error?: string | null;
}
export interface MetricSeries { metric?: Record<string, string>; value?: [number, string] }
export interface MetricResponse { source: string; metric: string; service: string; query: string; data?: { resultType?: string; result?: MetricSeries[] } }
