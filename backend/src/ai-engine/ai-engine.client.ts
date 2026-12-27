import { Injectable, ServiceUnavailableException, GatewayTimeoutException, BadGatewayException, HttpException } from '@nestjs/common';
import { HttpService } from '@nestjs/axios';
import { ConfigService } from '@nestjs/config';
import { AxiosError, AxiosRequestConfig } from 'axios';
import { firstValueFrom } from 'rxjs';

@Injectable()
export class AiEngineClient {
  private readonly baseUrl: string;
  private readonly timeout: number;

  constructor(private readonly http: HttpService, config: ConfigService) {
    this.baseUrl = (config.get<string>('AI_ENGINE_URL') ?? 'http://127.0.0.1:8000/internal').replace(/\/$/, '');
    this.timeout = Number(config.get<string>('AI_ENGINE_TIMEOUT_MS') ?? '30000');
    const target = new URL(this.baseUrl);
    if (!['127.0.0.1', 'localhost', '::1'].includes(target.hostname)) {
      throw new Error('AI_ENGINE_URL must point to localhost.');
    }
  }

  async request<T>(method: 'GET' | 'POST', path: string, data?: unknown, params?: Record<string, unknown>): Promise<T> {
    const config: AxiosRequestConfig = { method, url: `${this.baseUrl}${path}`, data, params, timeout: this.timeout, maxRedirects: 0 };
    try {
      const response = await firstValueFrom(this.http.request<T>(config));
      return response.data;
    } catch (caught) {
      const err = caught as AxiosError;
      if (err.code === 'ECONNABORTED' || err.code === 'ETIMEDOUT') {
        throw new GatewayTimeoutException(this.safeError('upstream_timeout', 'AI engine request timed out.'));
      }
      if (err.response) {
        const status = err.response.status;
        const mapped = [400, 403, 404, 409, 422, 503, 504].includes(status) ? status : 502;
        const body = err.response.data as { error?: { code?: string; message?: string } };
        throw new HttpException({ success: false, error: { code: body?.error?.code ?? 'upstream_error', message: body?.error?.message ?? 'AI engine rejected the request.' }, timestamp: new Date().toISOString() }, mapped);
      }
      throw new ServiceUnavailableException(this.safeError('upstream_unavailable', 'AI engine is unavailable.'));
    }
  }

  private safeError(code: string, message: string) {
    return { success: false, error: { code, message }, timestamp: new Date().toISOString() };
  }
}
