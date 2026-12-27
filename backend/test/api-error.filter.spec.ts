import { ApiErrorFilter } from '../src/common/api-error.filter';

function responseRecorder() {
  const result: { status?: number; body?: unknown } = {};
  return {
    result,
    response: {
      status(code: number) { result.status = code; return this; },
      json(body: unknown) { result.body = body; return this; },
    },
  };
}

describe('ApiErrorFilter', () => {
  it('returns the sanitized error envelope for unexpected failures', () => {
    const recorder = responseRecorder();
    const host = { switchToHttp: () => ({ getResponse: () => recorder.response }) } as any;
    new ApiErrorFilter().catch(new Error('secret detail'), host);
    expect(recorder.result.status).toBe(500);
    expect(recorder.result.body).toMatchObject({
      success: false,
      error: { code: 'internal_error', message: 'Request could not be completed.' },
    });
    expect(JSON.stringify(recorder.result.body)).not.toContain('secret detail');
  });
});
