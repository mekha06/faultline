import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, CircleAlert, FileText, History, Search, Shield, Signal } from 'lucide-react';
import { useIncidents, useInvestigations, useRemediations } from '../hooks/queries';
import { DataState, Empty, PageTitle, Panel, SeverityBadge, Status } from '../components/ui';
import { fullTime, relativeTime, titleCase } from '../utils/format';
import type { Incident, Investigation, Remediation } from '../types/api';

type EventKind = 'incident' | 'investigation' | 'remediation' | 'approval' | 'execution' | 'verification';
interface HistoryEvent { id: string; at: string; kind: EventKind; title: string; detail: string; status?: string; severity?: Incident['severity']; href: string; }

export default function ActivityPage() {
  const incidents = useIncidents();
  const investigations = useInvestigations();
  const remediations = useRemediations();
  const [search, setSearch] = useState('');
  const [kind, setKind] = useState('all');
  const [order, setOrder] = useState<'newest' | 'oldest'>('newest');
  const events = useMemo(() => buildHistory(incidents.data?.incidents ?? [], investigations.data?.investigations ?? [], remediations.data?.remediations ?? []).filter((event) => {
    const term = search.toLowerCase();
    return (kind === 'all' || event.kind === kind) && (!term || `${event.title} ${event.detail} ${event.status ?? ''}`.toLowerCase().includes(term));
  }).sort((a, b) => order === 'newest' ? b.at.localeCompare(a.at) : a.at.localeCompare(b.at)), [incidents.data, investigations.data, remediations.data, search, kind, order]);
  const loading = incidents.isLoading || investigations.isLoading || remediations.isLoading;
  const error = incidents.error || investigations.error || remediations.error;
  const hasData = Boolean(incidents.data && investigations.data && remediations.data);
  return <>
    <PageTitle eyebrow="OPERATOR ACTIVITY" title="Activity & History" description="A timeline assembled from recorded incident, investigation, and remediation timestamps. It is not a complete audit log." actions={<label className="search-control"><Search size={14} /><input aria-label="Search activity history" placeholder="Search activity…" value={search} onChange={(event) => setSearch(event.target.value)} /></label>} />
    <div className="history-notice"><History size={15} /><span>Events with timestamps are shown. Missing lifecycle timestamps are not reconstructed.</span></div>
    <div className="filter-bar"><label><span>Event type</span><select aria-label="Filter activity type" value={kind} onChange={(event) => setKind(event.target.value)}><option value="all">All event types</option><option value="incident">Incidents</option><option value="investigation">Investigations</option><option value="approval">Approvals</option><option value="execution">Execution</option><option value="verification">Verification</option><option value="remediation">Remediation</option></select></label><label><span>Order</span><select aria-label="Activity sort order" value={order} onChange={(event) => setOrder(event.target.value as 'newest' | 'oldest')}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label><span className="result-count">{events.length} timestamped events</span></div>
    <Panel className="flush-panel"><DataState isLoading={loading} error={error} hasData={hasData} empty={<Empty title="No history records" detail="The APIs have not returned incident, investigation, or remediation history." />} onRetry={() => { void incidents.refetch(); void investigations.refetch(); void remediations.refetch(); }}>
      {events.length ? <div className="unified-timeline">{events.map((event) => <HistoryRow key={event.id} event={event} />)}</div> : <Empty title="No matching events" detail="Try another event type or search term." />}
    </DataState></Panel>
  </>;
}

function buildHistory(incidents: Incident[], investigations: Investigation[], remediations: Remediation[]): HistoryEvent[] {
  const events: HistoryEvent[] = [];
  for (const item of incidents) {
    events.push({ id: `incident:${item.incident_id}:detected`, at: item.detected_at, kind: 'incident', title: 'Incident detected', detail: `${item.title} · ${item.service}`, status: item.status, severity: item.severity, href: `/incidents/${item.incident_id}` });
    if (item.resolved_at) events.push({ id: `incident:${item.incident_id}:resolved`, at: item.resolved_at, kind: 'incident', title: 'Incident resolved', detail: `${item.service} · ${item.incident_id.slice(0, 8)}`, status: 'resolved', severity: item.severity, href: `/incidents/${item.incident_id}` });
  }
  for (const item of investigations) {
    events.push({ id: `investigation:${item.investigation_id}:created`, at: item.created_at, kind: 'investigation', title: 'Investigation submitted', detail: item.query, status: item.status, href: `/investigations/${item.investigation_id}` });
    if (item.started_at) events.push({ id: `investigation:${item.investigation_id}:started`, at: item.started_at, kind: 'investigation', title: 'Investigation started', detail: item.query, status: item.status, href: `/investigations/${item.investigation_id}` });
    if (item.completed_at) events.push({ id: `investigation:${item.investigation_id}:completed`, at: item.completed_at, kind: 'investigation', title: 'Investigation finished', detail: item.query, status: item.status, href: `/investigations/${item.investigation_id}` });
  }
  for (const item of remediations) {
    const href = `/remediation/${item.remediation_id}`;
    events.push({ id: `remediation:${item.remediation_id}:created`, at: item.created_at, kind: 'remediation', title: 'Remediation proposed', detail: `${item.service} · ${titleCase(item.action)}`, status: item.status, severity: item.severity, href });
    if (item.approved_at) events.push({ id: `remediation:${item.remediation_id}:approved`, at: item.approved_at, kind: 'approval', title: 'Remediation approved', detail: `${item.service} · operator ${item.approved_by || 'not recorded'}`, status: 'approved', severity: item.severity, href });
    if (item.rejected_at) events.push({ id: `remediation:${item.remediation_id}:rejected`, at: item.rejected_at, kind: 'approval', title: 'Remediation rejected', detail: `${item.service} · ${item.rejection_reason || 'No reason recorded'}`, status: 'rejected', severity: item.severity, href });
    if (item.execution_started_at) events.push({ id: `remediation:${item.remediation_id}:execution-started`, at: item.execution_started_at, kind: 'execution', title: 'Execution started', detail: `${item.service} · ${titleCase(item.action)}`, status: 'executing', severity: item.severity, href });
    if (item.execution_completed_at) events.push({ id: `remediation:${item.remediation_id}:execution-completed`, at: item.execution_completed_at, kind: 'execution', title: 'Command execution finished', detail: `${item.service}${item.execution_result?.return_code === undefined ? '' : ` · return code ${item.execution_result.return_code}`}`, status: item.execution_result?.success ? 'succeeded' : item.status, severity: item.severity, href });
    if (item.verification_result && item.completed_at) events.push({ id: `remediation:${item.remediation_id}:verification-completed`, at: item.completed_at, kind: 'verification', title: 'Recovery verification finished', detail: item.verification_result.message || item.service, status: item.verification_result.success ? 'succeeded' : 'verification_failed', severity: item.severity, href });
  }
  return events.filter((event) => event.at && !Number.isNaN(new Date(event.at).getTime()));
}

function HistoryRow({ event }: { event: HistoryEvent }) {
  const Icon = event.kind === 'incident' ? CircleAlert : event.kind === 'investigation' ? FileText : event.kind === 'approval' ? Shield : event.kind === 'execution' ? Check : Signal;
  return <Link className="history-event" to={event.href}><div className={`history-event-icon event-${event.kind}`}><Icon size={15} /></div><div className="history-event-body"><div className="history-event-head"><strong>{event.title}</strong><span className="history-event-date" title={fullTime(event.at)}>{relativeTime(event.at)}</span></div><span className="history-event-detail">{event.detail}</span><div className="history-event-tags"><Status value={event.status} />{event.severity && <SeverityBadge value={event.severity} />}</div></div></Link>;
}
