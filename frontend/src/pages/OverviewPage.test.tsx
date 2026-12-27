import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { InfrastructureResponse } from '../types/api';
import OverviewPage from './OverviewPage';

afterEach(() => vi.restoreAllMocks());

describe('overview live data', () => {
  it('shows running/healthy from string status fields and does not auto-start monitoring', async () => {
    const inventory: InfrastructureResponse = {
      source: 'docker', project: 'netsentinel', timestamp: '2026-12-27T10:00:00Z',
      total_containers: 5, running: 5, not_running: 0, healthy: 5, unhealthy: 0, starting: 0,
      health_not_configured: 0, health_unknown: 0, containers_with_restarts: 0, oom_killed: 0,
      inspection_failures: 0, missing_services: [], issues: [],
      containers: ['api-gateway', 'user-service', 'product-service', 'order-service', 'payment-service'].map((service) => ({ service, status: 'running', health: 'healthy', restart_count: 0, oom_killed: false })),
    };
    const start = vi.spyOn(api, 'startMonitor').mockResolvedValue({ running: true, cycle: 0, active_incidents: 0, anomalies: 0, last_scan: null, last_error: null, remediation_enabled: false });
    const stop = vi.spyOn(api, 'stopMonitor').mockResolvedValue({ running: false, cycle: 0, active_incidents: 0, anomalies: 0, last_scan: null, last_error: null, remediation_enabled: true });
    vi.spyOn(api, 'health').mockResolvedValue({ success: true, backend: 'available', engine: { available: true }, timestamp: '2026-12-27T10:00:00Z' });
    vi.spyOn(api, 'monitor').mockResolvedValue({ running: false, cycle: 8, active_incidents: 0, anomalies: 1, last_scan: null, last_error: null, remediation_enabled: true });
    vi.spyOn(api, 'infrastructure').mockResolvedValue(inventory);
    vi.spyOn(api, 'incidents').mockResolvedValue({ incidents: [] });
    vi.spyOn(api, 'investigations').mockResolvedValue({ investigations: [] });
    vi.spyOn(api, 'remediations').mockResolvedValue({ remediations: [] });
    vi.spyOn(api, 'metric').mockImplementation(async (metric, service) => ({ source: 'prometheus', metric, service: service ?? 'all', query: '', data: { result: [] } }));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><MemoryRouter><OverviewPage /></MemoryRouter></QueryClientProvider>);

    expect(await screen.findByText('payment-service')).toBeInTheDocument();
    expect(screen.getAllByText('Running')).toHaveLength(5);
    expect(screen.getAllByText('Healthy')).toHaveLength(5);
    expect(screen.getByLabelText(/enable controlled remediation/i)).not.toBeChecked();
    expect(screen.getByText(/currently enabled in configuration/i)).toBeInTheDocument();
    expect(start).not.toHaveBeenCalled();
    expect(stop).not.toHaveBeenCalled();
  });
});
