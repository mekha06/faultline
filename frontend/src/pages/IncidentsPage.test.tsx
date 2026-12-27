import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import IncidentsPage from './IncidentsPage';

afterEach(() => vi.restoreAllMocks());

const item = (id: string, title: string, status: 'investigated' | 'resolved') => ({
  incident_id: id, fingerprint: `service_unavailable:${id}`, service: 'payment-service', title,
  severity: 'high' as const, status, detected_at: '2026-12-27T10:00:00Z',
  resolved_at: status === 'resolved' ? '2026-12-27T10:05:00Z' : null,
  signal: { rule: 'service_unavailable', service: 'payment-service', severity: 'high' as const, source: 'docker', description: title, detected_at: '2026-12-27T10:00:00Z' },
  investigation_id: null, investigation_report: null, investigation_status: null,
  remediation_id: null, remediation_action: null, remediation_status: null, remediation_error: null,
});

describe('incident history filters', () => {
  it('keeps resolved history visible in All history and separates active records', async () => {
    vi.spyOn(api, 'incidents').mockResolvedValue({ incidents: [item('id-active', 'Current payment incident', 'investigated'), item('id-resolved', 'Resolved payment incident', 'resolved')] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}><MemoryRouter><IncidentsPage /></MemoryRouter></QueryClientProvider>);
    expect(await screen.findByText('Current payment incident')).toBeInTheDocument();
    expect(screen.getByText('Resolved payment incident')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Incident status filter'), { target: { value: 'active' } });
    expect(screen.getByText('Current payment incident')).toBeInTheDocument();
    expect(screen.queryByText('Resolved payment incident')).not.toBeInTheDocument();
  });
});
