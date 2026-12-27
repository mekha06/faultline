import type { HealthResponse, Incident, InfrastructureResponse, Investigation, MetricResponse, MonitorStatus, Remediation } from '../types/api';

const baseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:4000/api').replace(/\/$/, '');

export class ApiError extends Error {
  constructor(public readonly status: number, message: string, public readonly code?: string) {
    super(message);
    this.name = 'ApiError';
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers: { ...(init?.body ? { 'Content-Type': 'application/json' } : {}), ...init?.headers },
    });
  } catch {
    throw new ApiError(0, 'Cannot reach the NetSentinel API. Check that the local backend is running.');
  }
  const payload: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const record = payload && typeof payload === 'object' ? payload as { error?: { message?: string; code?: string } } : undefined;
    throw new ApiError(response.status, record?.error?.message || `Request failed with HTTP ${response.status}.`, record?.error?.code);
  }
  return payload as T;
}

const query = (values: Record<string, string | undefined>) => {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => { if (value) params.set(key, value); });
  const search = params.toString();
  return search ? `?${search}` : '';
};

export const api = {
  health: () => request<HealthResponse>('/health'),
  infrastructure: () => request<InfrastructureResponse>('/infrastructure'),
  metric: (metric: string, service = 'all') => request<MetricResponse>(`/metrics${query({ metric, service })}`),
  monitor: () => request<MonitorStatus>('/monitor/status'),
  startMonitor: (remediation_enabled: boolean) => request<MonitorStatus>('/monitor/start', { method: 'POST', body: JSON.stringify({ remediation_enabled }) }),
  stopMonitor: () => request<MonitorStatus>('/monitor/stop', { method: 'POST' }),
  incidents: (status?: string) => request<{ incidents: Incident[] }>(`/incidents${query({ status, limit: '500' })}`),
  incident: (id: string) => request<{ incident: Incident; investigation: Investigation | null }>(`/incidents/${encodeURIComponent(id)}`),
  investigations: () => request<{ investigations: Investigation[] }>('/investigations?limit=500'),
  investigation: (id: string) => request<Investigation>(`/investigations/${encodeURIComponent(id)}`),
  createInvestigation: (queryText: string) => request<{ investigation_id: string; status: string }>('/investigations', { method: 'POST', body: JSON.stringify({ query: queryText }) }),
  remediations: () => request<{ remediations: Remediation[] }>('/remediations'),
  remediation: (id: string) => request<Remediation>(`/remediations/${encodeURIComponent(id)}`),
  approveRemediation: (id: string, operator: string) => request<Remediation>(`/remediations/${encodeURIComponent(id)}/approve`, { method: 'POST', body: JSON.stringify({ operator }) }),
  rejectRemediation: (id: string, operator: string, reason: string) => request<Remediation>(`/remediations/${encodeURIComponent(id)}/reject`, { method: 'POST', body: JSON.stringify({ operator, reason }) }),
};

export const apiBaseUrl = baseUrl;
