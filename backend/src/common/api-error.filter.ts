import { ArgumentsHost, Catch, ExceptionFilter, HttpException, HttpStatus } from '@nestjs/common';

@Catch()
export class ApiErrorFilter implements ExceptionFilter {
  catch(exception: unknown, host: ArgumentsHost) {
    const response = host.switchToHttp().getResponse();
    const status = exception instanceof HttpException ? exception.getStatus() : HttpStatus.INTERNAL_SERVER_ERROR;
    const supplied = exception instanceof HttpException ? exception.getResponse() : undefined;
    if (supplied && typeof supplied === 'object' && 'success' in supplied && supplied.success === false && 'error' in supplied) {
      response.status(status).json(supplied);
      return;
    }
    const code = status === 400 || status === 422 ? 'invalid_input'
      : status === 403 ? 'policy_denied'
      : status === 404 ? 'not_found'
      : status === 409 ? 'state_conflict'
      : status === 504 ? 'upstream_timeout'
      : status === 503 ? 'upstream_unavailable'
      : status >= 500 ? 'internal_error' : 'request_failed';
    const message = status >= 500 ? 'Request could not be completed.'
      : status === 400 || status === 422 ? 'Request input failed validation.'
      : status === 404 ? 'Resource not found.'
      : status === 409 ? 'Resource state conflict.'
      : status === 403 ? 'Request denied by policy.'
      : 'Request failed.';
    response.status(status).json({ success: false, error: { code, message }, timestamp: new Date().toISOString() });
  }
}
