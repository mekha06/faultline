import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import RemediationPage from './RemediationPage';

const pending = {
  remediation_id: 'f50e8400-e29b-41d4-a716-446655440000',
  incident_id: 'c50e8400-e29b-41d4-a716-446655440000',
  investigation_id: null,
  service: 'payment-service',
  action: 'start_service' as const,
  reason: 'Container is stopped. Start the existing service after operator review.',
  severity: 'high' as const,
  status: 'pending_approval' as const,
  created_at: '2026-12-27T10:00:00Z',
};

afterEach(() => vi.restoreAllMocks());

describe('remediation confirmation flow', () => {
  it('requires a self-reported operator and prevents duplicate approval requests', async () => {
    let release!: (value: typeof pending) => void;
    const approvalResponse = new Promise<typeof pending>((resolve) => { release = resolve; });
    vi.spyOn(api, 'remediations').mockResolvedValue({ remediations: [pending] });
    const approve = vi.spyOn(api, 'approveRemediation').mockReturnValue(approvalResponse);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
    render(<QueryClientProvider client={client}><MemoryRouter><RemediationPage /></MemoryRouter></QueryClientProvider>);
    fireEvent.click(await screen.findByRole('button', { name: /approve/i }));
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText(/self-reported and are not authenticated/i)).toBeInTheDocument();
    const operator = screen.getByLabelText(/operator name/i);
    const confirm = screen.getByRole('button', { name: /confirm approval/i });
    expect(confirm).toBeDisabled();
    fireEvent.change(operator, { target: { value: 'Casey Operator' } });
    fireEvent.click(confirm);
    await waitFor(() => expect(confirm).toBeDisabled());
    fireEvent.click(confirm);
    expect(approve).toHaveBeenCalledTimes(1);
    expect(approve).toHaveBeenCalledWith(pending.remediation_id, 'Casey Operator');
    release(pending);
  });
});
