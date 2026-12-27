import { useState } from 'react';
import { Activity, AlertTriangle, Boxes, CheckCircle2, CircleAlert, Cpu, MemoryStick, Play, ShieldAlert, Square, Timer } from 'lucide-react';
import { Link } from 'react-router-dom';
import { MetricTile, TelemetryPanel } from '../components/charts';
import { Button, DataState, Empty, PageTitle, Panel, SeverityBadge, Status } from '../components/ui';
import { useHealth, useIncidents, useInfrastructure, useInvestigations, useMonitor, useMonitorMutation, useRemediations } from '../hooks/queries';
import { fullTime, relativeTime } from '../utils/format';
import { applicationContainerRows } from '../utils/infrastructure';
import { isPublicDemo } from '../config';

export default function OverviewPage() {
  const infra = useInfrastructure();
  const monitor = useMonitor();
  const incidents = useIncidents();
  const investigations = useInvestigations();
  const remediations = useRemediations();
  const health = useHealth();
  const start = useMonitorMutation('start');
  const stop = useMonitorMutation('stop');
  const [enableRemediation, setEnableRemediation] = useState(false);
  const pending = remediations.data?.remediations.filter((item) => item.status === 'pending_approval') ?? [];
  const applicationServices = infra.data ? applicationContainerRows(infra.data) : [];
  const recentIncidents = (incidents.data?.incidents ?? []).slice(0, 5);
  const recentInvestigations = (investigations.data?.investigations ?? []).slice(0, 4);
  const apiError = [infra, monitor, incidents, remediations].find((query) => query.isError)?.error;
  const refresh = () => { void infra.refetch(); void monitor.refetch(); void incidents.refetch(); void remediations.refetch(); void investigations.refetch(); };

  return <>
    <PageTitle eyebrow="SYSTEM OVERVIEW" title="Operations at a glance" description="Live infrastructure health, service telemetry, and operator activity." actions={!isPublicDemo && <div className="monitor-controls">{monitor.data?.running ? <Button variant="danger" disabled={stop.isPending} onClick={() => stop.mutate(false)}><Square size={13} />{stop.isPending ? 'Stopping…' : 'Stop monitoring'}</Button> : <Button variant="primary" disabled={start.isPending || health.isError} onClick={() => start.mutate(enableRemediation)}><Play size={13} />{start.isPending ? 'Starting…' : 'Start monitoring'}</Button>}</div>} />
    {apiError && <div className="inline-alert"><CircleAlert size={15} /><span>{apiError instanceof Error ? apiError.message : 'Some live data is unavailable.'}</span><button onClick={refresh}>Refresh data</button></div>}
    <Panel className="control-strip" title="Monitor control" description="Monitoring is operator-controlled. Remediation requires a separate explicit opt-in.">
      <div className="control-strip-body"><div className="monitor-state"><span className={`monitor-orb ${monitor.data?.running ? 'on' : ''}`} /><div><strong>{monitor.data?.running ? 'Monitoring active' : 'Monitoring stopped'}</strong><span>{monitor.data?.running ? `Cycle ${monitor.data.cycle} · scan ${relativeTime(monitor.data.last_scan)}` : monitor.data?.last_scan ? `Last scan ${fullTime(monitor.data.last_scan)}` : 'No monitor cycle has run yet.'}</span></div></div>
        {isPublicDemo ? <div className="toggle-row"><span><strong>Public demo is read only</strong><small>Monitoring and remediation controls are disabled for this deployment.</small></span></div> : <label className="toggle-row"><input type="checkbox" checked={enableRemediation} onChange={(event) => setEnableRemediation(event.target.checked)} disabled={monitor.data?.running || start.isPending} /><span className="toggle-visual" /><span><strong>Enable controlled remediation</strong><small>Requires human approval · currently {monitor.data?.remediation_enabled ? 'enabled in configuration' : 'disabled'}</small></span></label>}
        {monitor.data?.last_error && <span className="control-error">Last monitor error: {monitor.data.last_error}</span>}
      </div>
      <div className="control-foot"><span>Stopping monitoring does not erase the retained remediation configuration.</span><span>{start.error instanceof Error ? start.error.message : stop.error instanceof Error ? stop.error.message : start.isSuccess || stop.isSuccess ? 'Monitor control updated.' : ''}</span></div>
    </Panel>

    <DataState isLoading={infra.isLoading || monitor.isLoading || incidents.isLoading || remediations.isLoading} error={apiError} hasData={Boolean(infra.data && monitor.data && incidents.data && remediations.data)} empty={<Empty title="Waiting for the local API" detail="Start the NestJS gateway to load current infrastructure state." />} onRetry={refresh}>
      {infra.data && monitor.data && incidents.data && remediations.data && <>
        <div className="kpi-grid">
          <Kpi icon={Boxes} label="Containers" value={`${infra.data.running}/${infra.data.total_containers}`} detail={`${infra.data.not_running} not running`} tone="blue" />
          <Kpi icon={CheckCircle2} label="Healthy containers" value={`${infra.data.healthy}`} detail={infra.data.health_not_configured ? `${infra.data.health_not_configured} without checks` : `${infra.data.unhealthy} unhealthy`} tone="green" />
          <Kpi icon={ShieldAlert} label="Active incidents" value={`${monitor.data.active_incidents}`} detail={`${monitor.data.anomalies} current anomalies`} tone={monitor.data.active_incidents ? 'red' : 'slate'} />
          <Kpi icon={Timer} label="Pending approvals" value={`${pending.length}`} detail="Operator decision required" tone={pending.length ? 'amber' : 'slate'} />
        </div>
      </>}
    </DataState>

    <div className="telemetry-full-width"><TelemetryPanel /></div>

    <div className="metric-grid"><MetricTile metric="cpu_usage" label="CPU utilization" icon={Cpu} /><MetricTile metric="memory_usage" label="Memory working set" icon={MemoryStick} /><MetricTile metric="average_latency" label="Average latency" icon={Activity} /><MetricTile metric="request_rate" label="Request rate" icon={Activity} /><MetricTile metric="http_error_rate" label="HTTP errors" icon={AlertTriangle} /><MetricTile metric="telemetry_availability" label="Telemetry availability" icon={CheckCircle2} /></div>

    <div className="overview-grid bottom-grid">
      <Panel className="service-health-panel" title="MiniCommerce services" description={infra.data ? `Docker project · ${infra.data.project}` : 'Application and platform components'} action={<Link className="text-link" to="/infrastructure">View all <span>→</span></Link>}>
        <div className="service-list">{applicationServices.map((container) => <Link to="/infrastructure" className="service-row" key={container.service}><span className="service-glyph"><Activity size={14} /></span><span className="service-name">{container.service}</span><span className="service-health-copy">Container · health</span><Status value={container.status} /><Status value={container.health} /></Link>)}</div>
        {!applicationServices.length && <Empty title="Container data unavailable" detail="Docker inventory has not returned application service records." />}
        <div className="health-legend"><span><i className="legend-green" /> healthy</span><span><i className="legend-amber" /> no health check</span><span><i className="legend-red" /> unhealthy</span></div>
      </Panel>
      <Panel title="Recent incidents" description="Latest detected and resolved events" action={<Link className="text-link" to="/incidents">All incidents <span>→</span></Link>}>
        {recentIncidents.length ? <div className="compact-list">{recentIncidents.map((item) => <Link className="compact-row" key={item.incident_id} to={`/incidents/${item.incident_id}`}><SeverityBadge value={item.severity} /><span className="compact-main"><strong>{item.title}</strong><small>{item.service} · {relativeTime(item.detected_at)}</small></span><Status value={item.status} /></Link>)}</div> : <Empty title="No incident records" detail="The API has not returned incident history." />}
      </Panel>
      <Panel title="AI activity" description="Investigation status from the engine" action={<Link className="text-link" to="/investigations">Investigation history <span>→</span></Link>}>
        {recentInvestigations.length ? <div className="compact-list">{recentInvestigations.map((job) => <Link className="activity-row" key={job.investigation_id} to={`/investigations/${job.investigation_id}`}><span className="activity-icon"><Activity size={14} /></span><span className="compact-main"><strong>{job.query}</strong><small><code>{job.investigation_id.slice(0, 8)}</code> · {relativeTime(job.created_at)}</small></span><Status value={job.status} /></Link>)}</div> : <Empty title="No investigation activity" detail="Submitted and linked investigations will appear here." />}
      </Panel>
    </div>
  </>;
}

function Kpi({ icon: Icon, label, value, detail, tone }: { icon: React.ElementType; label: string; value: string; detail: string; tone: string }) {
  return <div className="kpi-card"><div className="kpi-head"><span>{label}</span><span className={`kpi-icon kpi-${tone}`}><Icon size={15} /></span></div><strong className="kpi-value">{value}</strong><span className="kpi-detail">{detail}</span></div>;
}
