import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../api/client';

export const keys = {
  health: ['health'] as const,
  infra: ['infrastructure'] as const,
  monitor: ['monitor'] as const,
  incidents: ['incidents'] as const,
  remediations: ['remediations'] as const,
  investigations: ['investigations'] as const,
  metric: (name: string, service: string) => ['metric', name, service] as const,
  incident: (id: string) => ['incident', id] as const,
  investigation: (id: string) => ['investigation', id] as const,
};

export function useHealth() { return useQuery({ queryKey: keys.health, queryFn: api.health, refetchInterval: 5000, retry: false }); }
export function useMonitor() { return useQuery({ queryKey: keys.monitor, queryFn: api.monitor, refetchInterval: 5000, retry: false }); }
export function useInfrastructure() { return useQuery({ queryKey: keys.infra, queryFn: api.infrastructure, refetchInterval: 12000, retry: false }); }
export function useIncidents(status?: string) { return useQuery({ queryKey: [...keys.incidents, status], queryFn: () => api.incidents(status), refetchInterval: 7000, retry: false }); }
export function useRemediations() {
  return useQuery({
    queryKey: keys.remediations,
    queryFn: api.remediations,
    refetchInterval: (query) => query.state.data?.remediations.some((item) => ['approved', 'executing', 'verifying'].includes(item.status)) ? 2500 : 7000,
    retry: false,
  });
}
export function useInvestigations() {
  return useQuery({
    queryKey: keys.investigations,
    queryFn: api.investigations,
    refetchInterval: (query) => query.state.data?.investigations.some((item) => ['queued', 'running', 'investigating'].includes(item.status)) ? 2500 : 10000,
    retry: false,
  });
}
export function useMetric(name: string, service = 'all') { return useQuery({ queryKey: keys.metric(name, service), queryFn: () => api.metric(name, service), refetchInterval: 12000, retry: false }); }
export function useIncident(id: string) { return useQuery({ queryKey: keys.incident(id), queryFn: () => api.incident(id), enabled: Boolean(id), retry: false }); }
export function useRemediation(id: string) {
  return useQuery({
    queryKey: ['remediation', id] as const,
    queryFn: () => api.remediation(id),
    enabled: Boolean(id),
    refetchInterval: (query) => ['approved', 'executing', 'verifying'].includes(query.state.data?.status ?? '') ? 2500 : false,
    retry: false,
  });
}
export function useInvestigation(id: string) {
  return useQuery({
    queryKey: keys.investigation(id),
    queryFn: () => api.investigation(id),
    enabled: Boolean(id),
    refetchInterval: (query) => ['queued', 'running', 'investigating'].includes(query.state.data?.status ?? '') ? 2500 : false,
    retry: false,
  });
}

function invalidateConflict(error: unknown, client: ReturnType<typeof useQueryClient>) {
  if (typeof error === 'object' && error !== null && 'status' in error && error.status === 409) {
    void client.invalidateQueries({ queryKey: keys.monitor });
    void client.invalidateQueries({ queryKey: keys.incidents });
    void client.invalidateQueries({ queryKey: keys.remediations });
  }
}

export function useMonitorMutation(action: 'start' | 'stop') {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (enabled: boolean) => action === 'start' ? api.startMonitor(enabled) : api.stopMonitor(),
    onSuccess: () => client.invalidateQueries({ queryKey: keys.monitor }),
    onError: (error) => invalidateConflict(error, client),
  });
}

export function useInvestigationMutation() {
  const client = useQueryClient();
  return useMutation({ mutationFn: api.createInvestigation, onSuccess: () => client.invalidateQueries({ queryKey: keys.investigations }) });
}

export function useRemediationMutation(action: 'approve' | 'reject') {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, operator, reason }: { id: string; operator: string; reason?: string }) => action === 'approve'
      ? api.approveRemediation(id, operator)
      : api.rejectRemediation(id, operator, reason || ''),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: keys.remediations }),
        client.invalidateQueries({ queryKey: keys.incidents }),
      ]);
    },
    onError: (error) => invalidateConflict(error, client),
  });
}
