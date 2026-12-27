import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { DataState, SeverityBadge, Status } from './ui';
import { mapStatus } from '../utils/status';

describe('dashboard status primitives', () => {
  it('renders distinct accessible severity and service state labels', () => {
    render(<><SeverityBadge value="critical" /><Status value="not_configured" /><Status value={undefined} /></>);
    expect(screen.getByText('critical')).toBeInTheDocument();
    expect(screen.getByText('Not Configured')).toBeInTheDocument();
    expect(screen.getByText('Unknown')).toBeInTheDocument();
    expect(mapStatus(undefined)).toMatchObject({ key: 'unknown', label: 'Unknown', tone: 'muted' });
  });

  it.each([
    ['running', 'Running', 'good'], ['healthy', 'Healthy', 'good'], ['unhealthy', 'Unhealthy', 'bad'],
    ['starting', 'Starting', 'warn'], ['exited', 'Exited', 'bad'], ['missing', 'Missing', 'bad'],
  ])('maps operational state %s', (value, label, tone) => {
    expect(mapStatus(value)).toMatchObject({ label, tone });
  });

  it('distinguishes loading, empty, and error states', () => {
    const { rerender } = render(<DataState isLoading error={undefined} hasData={false} empty={<span>Empty history</span>}>Data</DataState>);
    expect(screen.getByText('Loading live data…')).toBeInTheDocument();
    rerender(<DataState isLoading={false} error={undefined} hasData={false} empty={<span>Empty history</span>}>Data</DataState>);
    expect(screen.getByText('Empty history')).toBeInTheDocument();
    rerender(<DataState isLoading={false} error={new Error('Local API is offline')} hasData={false}>Data</DataState>);
    expect(screen.getByText('Local API is offline')).toBeInTheDocument();
  });
});
