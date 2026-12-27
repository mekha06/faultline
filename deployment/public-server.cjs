'use strict';

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const { URL } = require('node:url');
const { pipeline } = require('node:stream/promises');

const HOST = '127.0.0.1';
const PORT = 8088;
const URL_PARSE_BASE = 'http://127.0.0.1';
const UPSTREAM = 'http://127.0.0.1:4000';
const MAX_UPSTREAM_BYTES = 2 * 1024 * 1024;
const REQUEST_TIMEOUT_MS = 8000;
const MAX_CONCURRENT = 24;
const RATE_WINDOW_MS = 60_000;
const RATE_LIMIT = 120;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const SERVICE = /^[a-zA-Z0-9_.-]{1,80}$/;
const METRICS = new Set(['cpu_usage', 'memory_usage', 'average_latency', 'request_rate', 'http_error_rate', 'telemetry_availability']);
const METRIC_SERVICES = new Set(['all', 'api-gateway', 'user-service', 'product-service', 'order-service', 'payment-service']);
const STATUSES = new Set(['detected', 'investigating', 'investigated', 'investigation_failed', 'resolved']);
const MIME = new Map([
  ['.html', 'text/html; charset=utf-8'], ['.js', 'text/javascript; charset=utf-8'], ['.mjs', 'text/javascript; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'], ['.json', 'application/json; charset=utf-8'], ['.svg', 'image/svg+xml'],
  ['.png', 'image/png'], ['.jpg', 'image/jpeg'], ['.jpeg', 'image/jpeg'], ['.webp', 'image/webp'], ['.ico', 'image/x-icon'],
  ['.woff', 'font/woff'], ['.woff2', 'font/woff2'], ['.ttf', 'font/ttf'], ['.txt', 'text/plain; charset=utf-8'],
]);

function safeString(value, max = 100) {
  return typeof value === 'string' && value.length <= max && /^[\w .:@/-]*$/.test(value) ? value : undefined;
}
function safeNumber(value) { return typeof value === 'number' && Number.isFinite(value) ? value : undefined; }
function safeBool(value) { return typeof value === 'boolean' ? value : undefined; }
function date(value) { return typeof value === 'string' && !Number.isNaN(Date.parse(value)) ? value : null; }
function obj(value) { return value && typeof value === 'object' && !Array.isArray(value) ? value : {}; }
function list(value) { return Array.isArray(value) ? value : []; }
function safeId(value) { return typeof value === 'string' && UUID.test(value) ? value : null; }

function projectHealth(raw) {
  const x = obj(raw);
  return { success: x.success === true, backend: x.backend === 'available' ? 'available' : 'unknown', engine: { available: obj(x.engine).available === true }, timestamp: date(x.timestamp) };
}
function projectInfrastructure(raw) {
  const x = obj(raw);
  const count = (key) => Number.isInteger(x[key]) && x[key] >= 0 ? x[key] : null;
  return {
    source: 'Docker', project: safeString(x.project, 80) || 'unknown', timestamp: date(x.timestamp),
    total_containers: count('total_containers'), running: count('running'), not_running: count('not_running'),
    healthy: count('healthy'), unhealthy: count('unhealthy'), starting: count('starting'),
    health_not_configured: count('health_not_configured'), health_unknown: count('health_unknown'),
    containers_with_restarts: count('containers_with_restarts'), oom_killed: count('oom_killed'),
    inspection_failures: count('inspection_failures'), missing_services: list(x.missing_services).filter((s) => typeof s === 'string' && SERVICE.test(s)),
    overall_status: safeString(x.overall_status, 40), issues: [],
    containers: list(x.containers).slice(0, 200).map((row) => {
      const c = obj(row);
      return { service: safeString(c.service, 80) || 'unknown', status: safeString(c.status, 40) || 'unknown', health: safeString(c.health, 40) || 'unknown', restart_count: Number.isInteger(c.restart_count) && c.restart_count >= 0 ? c.restart_count : null, oom_killed: safeBool(c.oom_killed) };
    }),
  };
}
function projectMonitor(raw) {
  const x = obj(raw);
  return { running: x.running === true, cycle: Number.isInteger(x.cycle) ? x.cycle : 0, active_incidents: Number.isInteger(x.active_incidents) ? x.active_incidents : 0, anomalies: Number.isInteger(x.anomalies) ? x.anomalies : 0, last_scan: date(x.last_scan), last_error: null, remediation_enabled: x.remediation_enabled === true, recovery_warnings: [] };
}
function projectIncident(raw) {
  const x = obj(raw), signal = obj(x.signal);
  const service = safeString(x.service, 80) || 'unknown';
  return {
    incident_id: safeId(x.incident_id), fingerprint: 'redacted', service,
    title: `${service} incident`, severity: safeString(x.severity, 20) || 'unknown', status: safeString(x.status, 40) || 'unknown',
    detected_at: date(x.detected_at), resolved_at: date(x.resolved_at),
    signal: { rule: safeString(signal.rule, 80) || 'redacted', service, severity: safeString(signal.severity, 20) || safeString(x.severity, 20) || 'unknown', source: safeString(signal.source, 40) || 'redacted', description: 'Signal details are redacted in the public demo.', detected_at: date(signal.detected_at || x.detected_at) },
    investigation_id: safeId(x.investigation_id), investigation_report: null, investigation_status: safeString(x.investigation_status, 40) || null,
    remediation_id: safeId(x.remediation_id), remediation_action: safeString(x.remediation_action, 40) || null,
    remediation_status: safeString(x.remediation_status, 40) || null, remediation_error: null,
  };
}
function projectInvestigation(raw) {
  const x = obj(raw);
  const rounds = safeNumber(x.model_rounds) ?? null;
  const calls = safeNumber(x.tool_calls) ?? null;
  const evidence = list(x.evidence).slice(0, 100);
  const reportSummary = ['completed', 'budget_exhausted', 'insufficient_evidence', 'failed', 'investigation_failed'].includes(x.status)
    ? `Investigation reached status ${safeString(x.status, 40) || 'unknown'}. The agent recorded ${rounds === null ? 'an unavailable number of' : rounds} model rounds, ${calls === null ? 'an unavailable number of' : calls} tool calls, and ${evidence.length} evidence records. Detailed report prose and evidence payloads are withheld in the public demo.`
    : 'Investigation is in progress. Detailed prompts, report prose, and evidence payloads are withheld in the public demo.';
  return {
    investigation_id: safeId(x.investigation_id), status: safeString(x.status, 40) || 'unknown',
    query: 'Investigation prompt redacted in the public demo.', created_at: date(x.created_at), started_at: date(x.started_at), completed_at: date(x.completed_at),
    report: reportSummary, final_report: reportSummary,
    evidence: evidence.map((e, index) => {
      const item = obj(e);
      return { evidence_id: safeId(item.evidence_id) || `public-evidence-${index + 1}`, source: safeString(item.source, 40) || 'redacted', tool: safeString(item.tool, 60) || 'redacted', success: safeBool(item.success), summary: 'Evidence was collected; payload details are redacted in the public demo.' };
    }),
    error: null, model_rounds: rounds, tool_calls: calls,
    termination_reason: safeString(x.termination_reason, 40) || null,
  };
}
function projectRemediation(raw) {
  const x = obj(raw), execution = obj(x.execution_result), verification = obj(x.verification_result);
  return {
    remediation_id: safeId(x.remediation_id), incident_id: safeId(x.incident_id), investigation_id: safeId(x.investigation_id),
    service: safeString(x.service, 80) || 'unknown', action: safeString(x.action, 40) || 'unknown',
    reason: 'Proposal details are redacted in the public demo.', severity: safeString(x.severity, 20) || 'unknown', status: safeString(x.status, 40) || 'unknown',
    created_at: date(x.created_at), approved_by: null, approved_at: date(x.approved_at), rejected_by: null, rejected_at: date(x.rejected_at),
    rejection_reason: x.rejected_at ? 'Decision details are redacted in the public demo.' : null,
    execution_started_at: date(x.execution_started_at), execution_completed_at: date(x.execution_completed_at),
    execution_result: x.execution_result ? { success: safeBool(execution.success), return_code: safeNumber(execution.return_code), duration_seconds: safeNumber(execution.duration_seconds), message: 'Command details are redacted in the public demo.' } : null,
    verification_result: x.verification_result ? { success: safeBool(verification.success), attempts: safeNumber(verification.attempts), message: 'Verification details are redacted in the public demo.' } : null,
    completed_at: date(x.completed_at), error: null,
  };
}
function projectMetric(raw, requestedMetric, requestedService) {
  const x = obj(raw), data = obj(x.data);
  const result = list(data.result).slice(0, 200).map((series) => {
    const s = obj(series), value = Array.isArray(s.value) && s.value.length === 2 ? [safeNumber(s.value[0]), typeof s.value[1] === 'string' && /^-?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(s.value[1]) ? s.value[1] : null] : null;
    const labels = obj(s.metric), service = safeString(labels.service, 80) || safeString(labels.container_label_com_docker_compose_service, 80);
    return { metric: service ? { service_name: service } : {}, value };
  }).filter((s) => s.value && s.value[0] !== undefined && s.value[1] !== null);
  return { source: 'Prometheus', metric: requestedMetric, service: requestedService, data: { resultType: data.resultType === 'vector' ? 'vector' : 'unknown', result } };
}

function safeError(status) {
  const mapped = [400, 403, 404, 409, 422, 503, 504].includes(status) ? status : 502;
  const messages = { 400: 'The public request was invalid.', 403: 'This operation is not available in the public demo.', 404: 'The requested record was not found.', 409: 'The record changed; refresh and review its current state.', 422: 'The request could not be validated.', 503: 'The local service is temporarily unavailable.', 504: 'The local service request timed out.', 502: 'The local service returned an unexpected response.' };
  return { status: mapped, body: { success: false, error: { code: 'public_request_failed', message: messages[mapped] }, timestamp: new Date().toISOString() } };
}
function sendJson(res, status, body, extraHeaders = {}) {
  const data = Buffer.from(JSON.stringify(body));
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': data.length, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', ...extraHeaders });
  res.end(data);
}
async function readLimited(response, maxBytes) {
  const declared = Number(response.headers.get('content-length'));
  if (Number.isFinite(declared) && declared > maxBytes) throw new Error('response_too_large');
  const chunks = []; let total = 0;
  for await (const chunk of response.body) {
    total += chunk.length;
    if (total > maxBytes) throw new Error('response_too_large');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks, total);
}

function parseApi(pathname, searchParams) {
  const allowed = (keys) => [...searchParams.keys()].every((key) => keys.includes(key)) && [...new Set(searchParams.keys())].length === [...searchParams.keys()].length;
  if (pathname === '/api/health' && allowed([])) return { upstreamPath: '/api/health', project: projectHealth };
  if (pathname === '/api/infrastructure' && allowed([])) return { upstreamPath: '/api/infrastructure', project: projectInfrastructure };
  if (pathname === '/api/monitor/status' && allowed([])) return { upstreamPath: '/api/monitor/status', project: projectMonitor };
  if (pathname === '/api/metrics' && allowed(['metric', 'service'])) {
    const metric = searchParams.get('metric'), service = searchParams.get('service') || 'all';
    if (!METRICS.has(metric) || !METRIC_SERVICES.has(service) || !SERVICE.test(service)) return null;
    return { upstreamPath: `/api/metrics?metric=${encodeURIComponent(metric)}&service=${encodeURIComponent(service)}`, project: (raw) => projectMetric(raw, metric, service) };
  }
  if (pathname === '/api/incidents' && allowed(['status', 'limit'])) {
    const status = searchParams.get('status'), limit = searchParams.get('limit') || '500';
    if (status && !STATUSES.has(status) || !/^(?:[1-9]\d{0,2}|500)$/.test(limit)) return null;
    return { upstreamPath: `/api/incidents?limit=${limit}${status ? `&status=${encodeURIComponent(status)}` : ''}`, project: (raw) => ({ incidents: list(obj(raw).incidents).slice(0, Number(limit)).map(projectIncident) }) };
  }
  if (pathname === '/api/investigations' && allowed(['limit'])) {
    const limit = searchParams.get('limit') || '500';
    if (!/^(?:[1-9]\d{0,2}|500)$/.test(limit)) return null;
    return { upstreamPath: `/api/investigations?limit=${limit}`, project: (raw) => ({ investigations: list(obj(raw).investigations).slice(0, Number(limit)).map(projectInvestigation) }) };
  }
  if (pathname === '/api/remediations' && allowed([])) return { upstreamPath: '/api/remediations', project: (raw) => ({ remediations: list(obj(raw).remediations).slice(0, 500).map(projectRemediation) }) };
  let match = pathname.match(/^\/api\/incidents\/([^/]+)$/);
  if (match && allowed([]) && UUID.test(match[1])) return { upstreamPath: `/api/incidents/${match[1]}`, project: (raw) => { const x = obj(raw); return { incident: projectIncident(x.incident), investigation: x.investigation ? projectInvestigation(x.investigation) : null }; } };
  match = pathname.match(/^\/api\/investigations\/([^/]+)$/);
  if (match && allowed([]) && UUID.test(match[1])) return { upstreamPath: `/api/investigations/${match[1]}`, project: projectInvestigation };
  match = pathname.match(/^\/api\/remediations\/([^/]+)$/);
  if (match && allowed([]) && UUID.test(match[1])) return { upstreamPath: `/api/remediations/${match[1]}`, project: projectRemediation };
  return null;
}

function createServer(options = {}) {
  const upstream = options.upstream || UPSTREAM;
  const distRoot = path.resolve(options.distRoot || path.join(__dirname, '..', 'frontend', 'dist'));
  const bindHost = options.host || HOST;
  const port = options.port ?? PORT;
  let active = 0;
  const rates = new Map();
  const server = http.createServer(async (req, res) => {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'no-referrer');
    if (req.method !== 'GET' && req.method !== 'HEAD') return sendJson(res, 405, { success: false, error: { code: 'read_only', message: 'Public demo access is read only.' } }, { Allow: 'GET, HEAD' });
    if (active >= MAX_CONCURRENT) return sendJson(res, 503, { success: false, error: { code: 'busy', message: 'The public demo is busy. Try again shortly.' } });
    const clientAddress = typeof req.headers['cf-connecting-ip'] === 'string' ? req.headers['cf-connecting-ip'] : '';
    const remote = net.isIP(clientAddress) ? clientAddress : req.socket.remoteAddress || 'unknown';
    const now = Date.now();
    const old = rates.get(remote);
    const rate = !old || now - old.started >= RATE_WINDOW_MS ? { started: now, count: 0 } : old;
    rate.count += 1; rates.set(remote, rate);
    if (rate.count > RATE_LIMIT) return sendJson(res, 429, { success: false, error: { code: 'rate_limited', message: 'Request limit reached. Try again in a minute.' } }, { 'Retry-After': '60' });
    active += 1;
    try {
      if (!String(req.url || '').startsWith('/')) return sendJson(res, 400, { success: false, error: { code: 'invalid_path', message: 'Malformed request path.' } });
      let url;
      try { url = new URL(req.url, URL_PARSE_BASE); } catch { return sendJson(res, 400, { success: false, error: { code: 'invalid_path', message: 'Malformed request path.' } }); }
      const rawPath = String(req.url || '').split('?', 1)[0];
      let decodedRawPath = rawPath;
      try { decodedRawPath = decodeURIComponent(rawPath); } catch { return sendJson(res, 400, { success: false, error: { code: 'invalid_path', message: 'Malformed request path.' } }); }
      if (url.origin !== URL_PARSE_BASE || /%(?:2f|5c|00)/i.test(rawPath) || decodedRawPath.includes('\\') || decodedRawPath.split('/').some((part) => part === '.' || part === '..') || url.pathname.includes('\\') || url.pathname.split('/').some((part) => part === '.' || part === '..')) {
        return sendJson(res, 400, { success: false, error: { code: 'invalid_path', message: 'Malformed request path.' } });
      }
      if (url.pathname.startsWith('/api')) {
        const route = parseApi(url.pathname, url.searchParams);
        if (!route) return sendJson(res, 404, { success: false, error: { code: 'not_allowlisted', message: 'This API route or query is not available in the public demo.' } });
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
        try {
          const upstreamResponse = await fetch(`${upstream}${route.upstreamPath}`, { method: 'GET', redirect: 'manual', signal: controller.signal, headers: { Accept: 'application/json' } });
          if (upstreamResponse.status >= 300 && upstreamResponse.status < 400) return sendJson(res, 502, safeError(502).body);
          if (!upstreamResponse.ok) { const error = safeError(upstreamResponse.status); return sendJson(res, error.status, error.body); }
          const bytes = await readLimited(upstreamResponse, MAX_UPSTREAM_BYTES);
          let raw;
          try { raw = JSON.parse(bytes.toString('utf8')); } catch { return sendJson(res, 502, safeError(502).body); }
          return sendJson(res, 200, route.project(raw));
        } catch (error) {
          const result = error && error.name === 'AbortError' ? safeError(504) : error && error.message === 'response_too_large' ? safeError(502) : safeError(503);
          return sendJson(res, result.status, result.body);
        } finally { clearTimeout(timeout); }
      }
      if (url.search) return sendJson(res, 400, { success: false, error: { code: 'unexpected_query', message: 'Query parameters are not supported for static files.' } });
      let decoded;
      try { decoded = decodeURIComponent(url.pathname); } catch { return sendJson(res, 400, { success: false, error: { code: 'invalid_path', message: 'Malformed request path.' } }); }
      if (decoded.includes('\\') || decoded.includes('\0') || decoded.split('/').some((part) => part === '.' || part === '..')) return sendJson(res, 400, { success: false, error: { code: 'invalid_path', message: 'Malformed request path.' } });
      const requested = path.resolve(distRoot, `.${decoded}`);
      if (requested !== distRoot && !requested.startsWith(`${distRoot}${path.sep}`)) return sendJson(res, 403, { success: false, error: { code: 'forbidden_path', message: 'Requested file is outside the production build.' } });
      let file = requested;
      try {
        const stat = await fs.promises.stat(file);
        if (stat.isDirectory()) file = path.join(file, 'index.html');
      } catch {
        if (path.extname(decoded)) return sendJson(res, 404, { success: false, error: { code: 'not_found', message: 'Static file not found.' } });
        file = path.join(distRoot, 'index.html');
      }
      const realRoot = await fs.promises.realpath(distRoot);
      const realFile = await fs.promises.realpath(file).catch(() => null);
      if (!realFile || (realFile !== realRoot && !realFile.startsWith(`${realRoot}${path.sep}`))) return sendJson(res, 404, { success: false, error: { code: 'not_found', message: 'Static file not found.' } });
      const stat = await fs.promises.stat(realFile);
      if (!stat.isFile() || stat.size > 10 * 1024 * 1024) return sendJson(res, 404, { success: false, error: { code: 'not_found', message: 'Static file not found.' } });
      res.writeHead(200, { 'Content-Type': MIME.get(path.extname(realFile).toLowerCase()) || 'application/octet-stream', 'Content-Length': stat.size, 'Cache-Control': path.basename(realFile) === 'index.html' ? 'no-cache' : 'public, max-age=3600' });
      if (req.method === 'HEAD') return res.end();
      await pipeline(fs.createReadStream(realFile), res);
    } catch {
      if (!res.headersSent) sendJson(res, 500, { success: false, error: { code: 'internal_error', message: 'The public server could not complete this request.' } });
      else res.destroy();
    } finally { active -= 1; }
  });
  return { server, listen: () => new Promise((resolve, reject) => { server.once('error', reject); server.listen(port, bindHost, () => { server.removeListener('error', reject); resolve(server.address()); }); }) };
}

if (require.main === module) {
  const app = createServer();
  app.listen().then(() => process.stdout.write(`NetSentinel public demo listening on http://${HOST}:${PORT}\n`)).catch(() => { process.stderr.write('Could not start the public demo server on 127.0.0.1:8088.\n'); process.exitCode = 1; });
}

module.exports = { createServer };
