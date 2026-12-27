import { useMemo, useState } from 'react';
import { Activity, AlertTriangle, Box, Cpu, Database, Eye, MemoryStick, Radio, RotateCw, Server, ShieldCheck } from 'lucide-react';
import { MetricTile, TelemetryPanel } from '../components/charts';
import { DataState, Empty, PageTitle, Panel, Status } from '../components/ui';
import { useInfrastructure } from '../hooks/queries';
import { mapStatus } from '../utils/status';
import { isApplicationService } from '../utils/infrastructure';

const databases = new Set(['postgres', 'redis']);

function groupFor(service: string) { return isApplicationService(service) ? 'Application' : databases.has(service) ? 'Database' : 'Observability'; }
function groupIcon(group: string) { return group === 'Application' ? Server : group === 'Database' ? Database : Activity; }
type InventoryRow = { service: string; status?: string; health?: string; restart_count?: number | null; oom_killed?: boolean };

export default function InfrastructurePage() {
  const inventory = useInfrastructure();
  const [service, setService] = useState('all');
  const containers = inventory.data?.containers ?? [];
  const rows: InventoryRow[] = [
    ...containers,
    ...(inventory.data?.missing_services ?? []).map((missing) => ({ service: missing, status: 'missing' })),
  ];
  const filtered = service === 'all' ? rows : rows.filter((item) => item.service === service);
  const groups = useMemo(() => ['Application', 'Database', 'Observability'].map((group) => ({ group, items: filtered.filter((item) => groupFor(item.service) === group) })).filter((entry) => entry.items.length), [filtered]);
  const services = [...new Set(rows.map((item) => item.service))].sort();

  return <>
    <PageTitle eyebrow="DOCKER INVENTORY" title="Infrastructure" description="Container state and Prometheus telemetry from the configured local stack." actions={<label className="filter-control"><span>Service</span><select aria-label="Filter infrastructure service" value={service} onChange={(event) => setService(event.target.value)}><option value="all">All services</option>{services.map((item) => <option value={item} key={item}>{item}</option>)}</select></label>} />
    <DataState isLoading={inventory.isLoading} error={inventory.error} hasData={Boolean(inventory.data)} empty={<Empty title="No infrastructure inventory" detail="The Docker inventory endpoint has not returned data." />} onRetry={() => void inventory.refetch()}>
      {inventory.data && <>
        <div className="kpi-grid infra-kpis">
          <InfraKpi label="Running" value={inventory.data.running} total={inventory.data.total_containers} icon={Box} tone="green" />
          <InfraKpi label="Healthy" value={inventory.data.healthy} total={inventory.data.total_containers} icon={ShieldCheck} tone="blue" />
          <InfraKpi label="Health checks missing" value={inventory.data.health_not_configured} total={inventory.data.total_containers} icon={Eye} tone="amber" />
          <InfraKpi label="Restarts observed" value={inventory.data.containers_with_restarts} total={undefined} icon={RotateCw} tone="slate" />
          <InfraKpi label="OOM killed" value={inventory.data.oom_killed} total={undefined} icon={AlertTriangle} tone={inventory.data.oom_killed ? 'red' : 'slate'} />
        </div>
        {inventory.data.missing_services.length > 0 && <div className="inline-alert"><AlertTriangle size={14} /><span>Expected services missing from Docker inventory: {inventory.data.missing_services.join(', ')}</span></div>}
        {inventory.data.inspection_failures > 0 && <div className="inline-alert"><AlertTriangle size={14} /><span>{inventory.data.inspection_failures} container inspection(s) failed. Details remain visible below.</span></div>}
        <div className="infra-telemetry-grid"><TelemetryPanel service={service} /><Panel title="Telemetry availability" description="Availability samples currently returned by Prometheus"><MetricTile metric="telemetry_availability" service={service} label={service === 'all' ? 'Reporting services' : `${service} availability`} icon={Radio} /><div className="telemetry-info"><span>Missing or empty telemetry is shown as unavailable.</span><span>Inventory source <code>{inventory.data.source}</code></span></div></Panel></div>
        <div className="metric-grid infra-metrics"><MetricTile metric="cpu_usage" service={service} label="CPU usage" icon={Cpu} /><MetricTile metric="memory_usage" service={service} label="Memory usage" icon={MemoryStick} /><MetricTile metric="request_rate" service={service} label="Request rate" icon={Activity} /><MetricTile metric="average_latency" service={service} label="Average latency" icon={Activity} /><MetricTile metric="http_error_rate" service={service} label="HTTP errors" icon={AlertTriangle} /></div>
        <div className="container-groups">{groups.map(({ group, items }) => { const Icon = groupIcon(group); return <Panel key={group} title={group} description={`${items.length} service record${items.length === 1 ? '' : 's'}`} className="container-group"><div className="table-wrap"><table><thead><tr><th>Service</th><th>State</th><th>Health</th><th>Restarts</th><th>Exit code</th><th>OOM status</th></tr></thead><tbody>{items.map((container) => <ContainerRow key={container.service} container={container} icon={<Icon size={14} />} />)}</tbody></table></div></Panel>; })}</div>
        {!rows.length && <Empty title="No containers discovered" detail="Docker returned no running or stopped project containers." />}
      </>}
    </DataState>
  </>;
}

function InfraKpi({ label, value, total, icon: Icon, tone }: { label: string; value: number; total?: number; icon: React.ElementType; tone: string }) {
  return <div className="kpi-card"><div className="kpi-head"><span>{label}</span><span className={`kpi-icon kpi-${tone}`}><Icon size={15} /></span></div><strong className="kpi-value">{value}{total !== undefined && <small> / {total}</small>}</strong><span className="kpi-detail">Current Docker inventory</span></div>;
}

function ContainerRow({ container, icon }: { container: InventoryRow; icon: React.ReactNode }) {
  const health = container.health;
  const healthState = mapStatus(health);
  return <tr><td><span className="container-name-cell"><span className="container-type-icon">{icon}</span><span><strong>{container.service}</strong></span></span></td>
    <td><Status value={container.status} /></td>
    <td>{healthState.key === 'not_configured' ? <span className="no-health" data-status={healthState.key}><span className="health-empty-dot" />{healthState.label}</span> : <Status value={health} />}</td>
    <td className="mono-cell">{container.restart_count ?? 'Unavailable'}</td><td className="text-muted">Unavailable</td><td>{container.oom_killed === undefined ? <span className="text-muted">Unavailable</span> : container.oom_killed ? <span className="oom-flag">OOM killed</span> : <span className="text-muted">No</span>}</td>
  </tr>;
}
