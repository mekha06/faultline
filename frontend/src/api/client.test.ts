import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api } from './client';

afterEach(() => vi.unstubAllGlobals());

describe('typed API client', () => {
  it('uses only the configured API route and preserves HTTP 409 errors', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: 'state_conflict', message: 'Incident changed.' } }), { status: 409, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(api.approveRemediation('rem-1', 'Operator')).rejects.toMatchObject({ status: 409, code: 'state_conflict', message: 'Incident changed.' });
    expect(fetchMock.mock.calls[0][0]).toContain('/api/remediations/rem-1/approve');
  });

  it('reports disconnected API state without leaking fetch internals', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('secret internal detail')));
    const error: unknown = await api.health().then(() => undefined).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as Error).message).toContain('Cannot reach');
    expect((error as Error).message).not.toContain('secret internal detail');
  });
});
