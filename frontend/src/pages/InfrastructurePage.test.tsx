import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { InfrastructureResponse } from '../types/api';
import InfrastructurePage from './InfrastructurePage';

afterEach(() => vi.restoreAllMocks());

describe('infrastructure response mapping', () => {
  it('renders the public summary shape without treating absent fields as stopped or unknown health', async () => {
    const inventory: InfrastructureResponse = {
      source: 'docker', project: 'netsentinel', timestamp: '2026-12-27T10:00:00Z',
      total_containers: 2, running: 2, not_running: 0, healthy: 1, unhealthy: 0, starting: 0,
      health_not_configured: 1, health_unknown: 0, containers_with_restarts: 0, oom_killed: 0,
      inspection_failures: 0, missing_services: ['redis'], overall_status: 'running_with_partial_health_coverage', issues: [],
      containers: [
        { service: 'payment-service', status: 'running', health: 'healthy', restart_count: 0, oom_killed: false },
        { service: 'postgres', status: 'running', health: 'not_configured', restart_count: null, oom_killed: false },
      ],
    };
    vi.spyOn(api, 'infrastructure').mockResolvedValue(inventory);
    vi.spyOn(api, 'metric').mockImplementation(async (metric, service) => ({ source: 'prometheus', metric, service: service ?? 'all', query: '', data: { result: [] } }));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><MemoryRouter><InfrastructurePage /></MemoryRouter></QueryClientProvider>);

    expect(await screen.findByText('payment-service', { selector: 'strong' })).toBeInTheDocument();
    expect(document.querySelectorAll('[data-status="running"]')).toHaveLength(2);
    expect(screen.getAllByText('Healthy')).toHaveLength(2);
    expect(screen.getByText('Not Configured')).toBeInTheDocument();
    expect(screen.getByText('Missing')).toBeInTheDocument();
    expect(screen.getByText('Unknown')).toBeInTheDocument();
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThan(0);
  });
});
