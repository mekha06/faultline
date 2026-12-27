'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { createServer } = require('./public-server.cjs');

const id = '11111111-1111-4111-8111-111111111111';

function listen(server) {
  return new Promise((resolve, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', () => resolve(server.address())); });
}
function close(server) { return new Promise((resolve) => server.close(resolve)); }
function jsonServer(handler) {
  return http.createServer((req, res) => handler(req, res));
}
function requestWithHost(port, requestPath, { host = 'cos-kills-double-crops.trycloudflare.com', method = 'GET' } = {}) {
  return new Promise((resolve, reject) => {
    const request = http.request({ host: '127.0.0.1', port, path: requestPath, method, headers: { Host: host } }, resolve);
    request.on('error', reject);
    request.end();
  });
}

test('public server serves SPA assets and explicit sanitized GET APIs only', async (t) => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'netsentinel-public-'));
  await fs.writeFile(path.join(root, 'index.html'), '<!doctype html><div id="root"></div>');
  await fs.mkdir(path.join(root, 'assets'));
  await fs.writeFile(path.join(root, 'assets', 'app.css'), 'body { color: white; }');
  const upstreamRequests = [];
  const upstream = jsonServer((req, res) => {
    upstreamRequests.push({ method: req.method, url: req.url, headers: req.headers });
    if (req.url === `/api/remediations/${id}`) {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ remediation_id: id, incident_id: id, service: 'payment-service', action: 'restart_service', reason: 'PRIVATE REASON', severity: 'high', status: 'succeeded', created_at: '2026-12-27T12:00:00Z', approved_by: 'PRIVATE OPERATOR', command: ['docker', 'restart', 'secret'], approved_at: '2026-12-27T12:01:00Z', execution_result: { success: true, command: ['docker', 'restart', 'secret'], stdout: 'PRIVATE OUTPUT', stderr: 'PRIVATE STDERR', return_code: 0, duration_seconds: 2 }, verification_result: { success: true, message: 'PRIVATE MESSAGE', checks: ['private'] } }));
      return;
    }
    if (req.url === '/api/investigations?limit=500') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ investigations: [{ investigation_id: id, status: 'completed', query: 'PRIVATE QUERY', created_at: '2026-12-27T12:00:00Z', started_at: '2026-12-27T12:00:01Z', completed_at: '2026-12-27T12:00:02Z', model_rounds: 3, tool_calls: 5, final_report: 'PRIVATE REPORT', evidence: [{ evidence_id: id, source: 'prometheus', tool: 'query_metric', success: true, data: { secret: 'PRIVATE EVIDENCE', path: 'C:\\internal\\secret' } }] }] }));
      return;
    }
    if (req.url === '/api/metrics?metric=cpu_usage&service=all') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ source: 'prometheus', metric: 'cpu_usage', query: 'PRIVATE PROMQL', data: { resultType: 'vector', result: [{ metric: { container_label_com_docker_compose_service: 'payment-service', private_label: 'PRIVATE LABEL' }, value: [123, '12.5'] }] } }));
      return;
    }
    if (req.url === '/api/monitor/status') { res.writeHead(302, { Location: 'http://127.0.0.1:1/private' }); res.end(); return; }
    res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ success: true }));
  });
  const upstreamAddress = await listen(upstream);
  const publicApp = createServer({ host: '127.0.0.1', port: 0, distRoot: root, upstream: `http://127.0.0.1:${upstreamAddress.port}` });
  const publicAddress = await publicApp.listen();
  const base = `http://127.0.0.1:${publicAddress.port}`;
  t.after(async () => { await close(publicApp.server); await close(upstream); await fs.rm(root, { recursive: true, force: true }); });

  const page = await fetch(`${base}/incidents/${id}`);
  assert.equal(page.status, 200);
  assert.match(page.headers.get('content-type'), /text\/html/);
  assert.match(await page.text(), /id="root"/);
  const asset = await fetch(`${base}/assets/app.css`);
  assert.equal(asset.headers.get('content-type'), 'text/css; charset=utf-8');
  assert.match(await asset.text(), /color: white/);

  const record = await fetch(`${base}/api/remediations/${id}`).then((response) => response.json());
  assert.equal(record.service, 'payment-service');
  assert.equal(record.status, 'succeeded');
  assert.equal(record.execution_result.success, true);
  assert.equal(record.execution_result.return_code, 0);
  assert.equal(record.approved_by, null);
  assert.equal(record.execution_result.command, undefined);
  assert.equal(record.execution_result.stdout, undefined);
  assert.equal(record.verification_result.checks, undefined);
  assert.equal(JSON.stringify(record).includes('PRIVATE'), false);
  assert.equal(upstreamRequests[0].method, 'GET');
  for (const forbiddenHeader of ['authorization', 'cookie', 'x-forwarded-for', 'x-forwarded-host', 'x-real-ip']) assert.equal(upstreamRequests[0].headers[forbiddenHeader], undefined);

  const investigations = await fetch(`${base}/api/investigations?limit=500`).then((response) => response.json());
  assert.equal(investigations.investigations[0].model_rounds, 3);
  assert.equal(investigations.investigations[0].evidence[0].tool, 'query_metric');
  assert.equal(investigations.investigations[0].evidence[0].data, undefined);
  assert.match(investigations.investigations[0].report, /3 model rounds, 5 tool calls, and 1 evidence records/);
  assert.equal(JSON.stringify(investigations).includes('PRIVATE'), false);

  const metric = await fetch(`${base}/api/metrics?metric=cpu_usage&service=all`).then((response) => response.json());
  assert.deepEqual(metric.data.result[0].metric, { service_name: 'payment-service' });
  assert.equal(metric.data.result[0].value[1], '12.5');
  assert.equal(JSON.stringify(metric).includes('PRIVATE'), false);

  const blockedMethod = await fetch(`${base}/api/monitor/start`, { method: 'POST', body: '{}' });
  assert.equal(blockedMethod.status, 405);
  const blockedRoute = await fetch(`${base}/api/remediations/${id}/approve`);
  assert.equal(blockedRoute.status, 404);
  const badQuery = await fetch(`${base}/api/monitor/status?include=everything`);
  assert.equal(badQuery.status, 404);
  const duplicateQuery = await fetch(`${base}/api/metrics?metric=cpu_usage&metric=memory_usage`);
  assert.equal(duplicateQuery.status, 404);
  const redirect = await fetch(`${base}/api/monitor/status`);
  assert.equal(redirect.status, 502);
  assert.equal(upstreamRequests.filter((item) => item.url.includes('/monitor/status')).length, 1);
});

test('server rejects malformed traversal paths without leaving the build root', async (t) => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'netsentinel-static-'));
  await fs.writeFile(path.join(root, 'index.html'), 'safe');
  const app = createServer({ host: '127.0.0.1', port: 0, distRoot: root, upstream: 'http://127.0.0.1:1' });
  const address = await app.listen();
  t.after(async () => { await close(app.server); await fs.rm(root, { recursive: true, force: true }); });
  const response = await new Promise((resolve, reject) => {
    const request = http.request({ host: '127.0.0.1', port: address.port, path: '/%2e%2e/%2e%2e/package.json', method: 'GET' }, resolve);
    request.on('error', reject); request.end();
  });
  assert.equal(response.statusCode, 400);
});

test('Cloudflare Host is accepted while request targets remain origin-form and local', async (t) => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'netsentinel-cloudflare-host-'));
  await fs.writeFile(path.join(root, 'index.html'), 'public demo shell');
  const upstreamRequests = [];
  const upstream = jsonServer((req, res) => {
    upstreamRequests.push({ method: req.method, url: req.url });
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ success: true, backend: 'available', engine: { available: true }, timestamp: '2026-12-27T12:00:00Z' }));
  });
  const upstreamAddress = await listen(upstream);
  const app = createServer({ port: 0, distRoot: root, upstream: `http://127.0.0.1:${upstreamAddress.port}` });
  const address = await app.listen();
  t.after(async () => { await close(app.server); await close(upstream); await fs.rm(root, { recursive: true, force: true }); });

  const page = await requestWithHost(address.port, '/');
  assert.equal(page.statusCode, 200);
  const api = await requestWithHost(address.port, '/api/health');
  assert.equal(api.statusCode, 200);
  assert.deepEqual(upstreamRequests, [{ method: 'GET', url: '/api/health' }]);

  for (const malformedPath of ['/bad%', '//attacker.example/', 'http://attacker.example/']) {
    const response = await requestWithHost(address.port, malformedPath);
    assert.equal(response.statusCode, 400, malformedPath);
  }
  const traversal = await requestWithHost(address.port, '/%2e%2e/secret');
  assert.equal(traversal.statusCode, 400);
  const mutation = await requestWithHost(address.port, '/api/monitor/start', { method: 'POST' });
  assert.equal(mutation.statusCode, 405);
  assert.deepEqual(upstreamRequests, [{ method: 'GET', url: '/api/health' }]);
});
