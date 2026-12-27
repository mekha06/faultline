import 'reflect-metadata';
import { HTTP_CODE_METADATA } from '@nestjs/common/constants';
import { of, throwError } from 'rxjs';
import { ApiController } from '../src/api.controller';
import { AiEngineClient } from '../src/ai-engine/ai-engine.client';

describe('HTTP response contract', () => {
  it('uses 202 for asynchronous submissions and 200 for monitor and rejection actions', () => {
    const status = (method: keyof ApiController) =>
      Reflect.getMetadata(HTTP_CODE_METADATA, ApiController.prototype[method]);
    expect(status('investigation')).toBe(202);
    expect(status('approve')).toBe(202);
    expect(status('monitorStart')).toBe(200);
    expect(status('monitorStop')).toBe(200);
    expect(status('reject')).toBe(200);
  });
});

describe('AI engine upstream errors', () => {
  it.each([400, 403, 404, 409, 422, 503])('preserves upstream status %i', async (status) => {
    const http = { request: jest.fn(() => throwError(() => ({
      response: { status, data: { error: { code: 'upstream_code', message: 'upstream message' } } },
    }))) } as any;
    const config = { get: jest.fn(() => 'http://127.0.0.1:8000/internal') } as any;
    const client = new AiEngineClient(http, config);
    await expect(client.request('GET', '/resource')).rejects.toMatchObject({
      status,
      response: expect.objectContaining({ error: { code: 'upstream_code', message: 'upstream message' } }),
    });
  });

  it('returns successful upstream payloads', async () => {
    const http = { request: jest.fn(() => of({ data: { ok: true } })) } as any;
    const config = { get: jest.fn(() => 'http://127.0.0.1:8000/internal') } as any;
    await expect(new AiEngineClient(http, config).request('GET', '/resource')).resolves.toEqual({ ok: true });
  });
});
