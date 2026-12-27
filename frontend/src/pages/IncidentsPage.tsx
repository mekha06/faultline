import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ArrowLeft, ChevronRight, Search, Timer } from 'lucide-react';
import { useIncident, useIncidents, useInvestigation } from '../hooks/queries';
import { DataState, Empty, ErrorState, PageTitle, Panel, SeverityBadge, Status } from '../components/ui';
import { fullTime, relativeTime, titleCase } from '../utils/format';
import type { Incident, Investigation } from '../types/api';

export default function IncidentsPage() {
  const { id } = useParams();
  return id ? <IncidentDetail id={id} /> : <IncidentList />;
}

function IncidentList() {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('all');
  const [severity, setSeverity] = useState('all');
  const query = useIncidents();
  const rows = useMemo(() => (query.data?.incidents ?? []).filter((incident) => {
    const term = search.toLowerCase();
    const matchesStatus = status === 'all' || (status === 'active' ? incident.status !== 'resolved' : incident.status === status);
    return matchesStatus && (severity === 'all' || incident.severity === severity) && (!term || [incident.title, incident.service, incident.fingerprint, incident.incident_id].some((value) => value.toLowerCase().includes(term)));
  }), [query.data, search, status, severity]);
  return <>
    <PageTitle eyebrow="DETECTION & RESPONSE" title="Incidents" description="Detected signals, linked investigations, and lifecycle status from runtime records." actions={<label className="search-control"><Search size={14} /><input aria-label="Search incidents" placeholder="Search incidents…" value={search} onChange={(event) => setSearch(event.target.value)} /></label>} />
    <div className="filter-bar"><span className="filter-label">FILTER BY</span><label><span>Status</span><select aria-label="Incident status filter" value={status} onChange={(event) => setStatus(event.target.value)}><option value="all">All history</option><option value="active">Active incidents</option><option value="detected">Detected</option><option value="investigating">Investigating</option><option value="investigated">Investigated</option><option value="investigation_failed">Investigation failed</option><option value="resolved">Resolved</option></select></label><label><span>Severity</span><select aria-label="Incident severity filter" value={severity} onChange={(event) => setSeverity(event.target.value)}><option value="all">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></label><span className="result-count">{rows.length} records</span></div>
    <Panel className="flush-panel"><DataState isLoading={query.isLoading} error={query.error} hasData={Boolean(query.data)} empty={<Empty title="No incident records" detail="The API has not returned incident history." />} onRetry={() => void query.refetch()}>{rows.length ? <IncidentTable incidents={rows} /> : <Empty title="No matching incidents" detail="Adjust the search or filters to see other records." />}</DataState></Panel>
  </>;
}

export function IncidentTable({ incidents }: { incidents: Incident[] }) {
  return <div className="table-wrap"><table><thead><tr><th>Severity</th><th>Incident</th><th>Service</th><th>Lifecycle</th><th>Detected</th><th>Linked records</th><th /></tr></thead><tbody>{incidents.map((item) => <tr key={item.incident_id}>
    <td><SeverityBadge value={item.severity} /></td><td><Link className="table-primary-link" to={`/incidents/${item.incident_id}`}>{item.title}</Link><small className="table-sub mono-cell">{item.incident_id.slice(0, 8)} · {item.fingerprint}</small></td>
    <td><span className="mono-cell">{item.service}</span></td><td><Status value={item.status} /></td><td title={fullTime(item.detected_at)}>{relativeTime(item.detected_at)}</td>
    <td><div className="linked-records">{item.investigation_id && <Link to={`/investigations/${item.investigation_id}`}>Investigation</Link>}{item.remediation_id && <Link to="/remediation">Remediation</Link>}{!item.investigation_id && !item.remediation_id && <span className="text-muted">—</span>}</div></td>
    <td><Link className="row-arrow" aria-label={`View incident ${item.incident_id}`} to={`/incidents/${item.incident_id}`}><ChevronRight size={15} /></Link></td>
  </tr>)}</tbody></table></div>;
}

function IncidentDetail({ id }: { id: string }) {
  const query = useIncident(id);
  const incident = query.data?.incident;
  const linked = useInvestigation(incident?.investigation_id ?? '');
  if (query.isLoading) return <div className="detail-state"><ErrorState message="Loading incident…" /></div>;
  if (query.error || !incident) return <><PageTitle title="Incident unavailable" /><ErrorState message={query.error instanceof Error ? query.error.message : 'Incident details are unavailable.'} onRetry={() => void query.refetch()} /></>;
  return <>
    <Link className="back-link" to="/incidents"><ArrowLeft size={14} /> All incidents</Link>
    <PageTitle eyebrow={`INCIDENT · ${incident.incident_id}`} title={incident.title} description={`${incident.service} · ${incident.fingerprint}`} actions={<><SeverityBadge value={incident.severity} /><Status value={incident.status} /></>} />
    <div className="detail-grid"><div className="detail-main">
      <Panel title="Detection signal" description="Signal values returned by the incident record"><div className="signal-grid"><SignalFact label="Rule" value={incident.signal.rule} /><SignalFact label="Source" value={incident.signal.source} /><SignalFact label="Observed" value={displayValue(incident.signal.observed_value)} /><SignalFact label="Threshold" value={displayValue(incident.signal.threshold)} /><SignalFact label="Detected at" value={fullTime(incident.signal.detected_at || incident.detected_at)} /><SignalFact label="Fingerprint" value={incident.fingerprint} mono /></div><p className="signal-description">{incident.signal.description}</p></Panel>
      <Panel title="Lifecycle" description="Only timestamps present in the API record are shown"><TimelineItem title="Incident detected" timestamp={incident.detected_at} detail={incident.signal.source} tone="blue" />{incident.investigation_id && <TimelineItem title="Investigation linked" detail={<Link to={`/investigations/${incident.investigation_id}`}>{incident.investigation_id} →</Link>} tone="purple" />}{incident.remediation_id && <TimelineItem title="Remediation linked" detail={<Link to="/remediation">{incident.remediation_id} →</Link>} tone="amber" />}{incident.resolved_at && <TimelineItem title="Incident resolved" timestamp={incident.resolved_at} tone="green" />}</Panel>
      {incident.investigation_id && <InvestigationEvidence investigation={linked.data ?? query.data?.investigation ?? undefined} loading={linked.isLoading} error={linked.error} />}
    </div><aside className="detail-aside">
      <Panel title="Incident state"><DetailValue label="Current status"><Status value={incident.status} /></DetailValue><DetailValue label="Severity"><SeverityBadge value={incident.severity} /></DetailValue><DetailValue label="Detected" value={fullTime(incident.detected_at)} /><DetailValue label="Resolved" value={incident.resolved_at ? fullTime(incident.resolved_at) : 'Not recorded'} /></Panel>
      <Panel title="Remediation"><DetailValue label="Status">{incident.remediation_status ? <Status value={incident.remediation_status} /> : 'No linked remediation'}</DetailValue><DetailValue label="Action" value={incident.remediation_action ? titleCase(incident.remediation_action) : '—'} />{incident.remediation_error && <div className="detail-warning">{incident.remediation_error}</div>}{incident.remediation_id && <Link className="button button-secondary full-button" to="/remediation">View remediation record <ChevronRight size={14} /></Link>}</Panel>
      <Panel title="Linked investigation"><DetailValue label="ID" value={incident.investigation_id || 'None'} mono /><DetailValue label="Investigation status" value={incident.investigation_status ? titleCase(incident.investigation_status) : 'Not started'} />{incident.investigation_id && <Link className="button button-secondary full-button" to={`/investigations/${incident.investigation_id}`}>Open report <ChevronRight size={14} /></Link>}</Panel>
    </aside></div>
  </>;
}

function InvestigationEvidence({ investigation, loading, error }: { investigation?: Investigation; loading: boolean; error: unknown }) {
  const [expanded, setExpanded] = useState<string | null>(null);
  if (loading) return <Panel title="Linked investigation"><div className="subtle-loading"><Timer size={14} /> Loading investigation record…</div></Panel>;
  if (!investigation) return <Panel title="Linked investigation"><p className="text-muted">{error instanceof Error ? error.message : 'The linked report is unavailable.'}</p></Panel>;
  const report = investigation.report || investigation.final_report;
  return <Panel title="AI investigation" description={`Status ${titleCase(investigation.status)} · AI conclusions are hypotheses unless evidence validates them`}>
    {report && <div className="markdown-body"><ReactMarkdown remarkPlugins={[remarkGfm]}>{report}</ReactMarkdown></div>}
    <div className="evidence-list">{(investigation.evidence ?? []).map((item, index) => { const key = item.evidence_id || `${item.source}-${index}`; return <div className="evidence-card" key={key}><button className="evidence-toggle" onClick={() => setExpanded(expanded === key ? null : key)}><span className="evidence-number">{String(index + 1).padStart(2, '0')}</span><span><strong>{String(item.tool || item.source || 'Evidence item')}</strong><small>{item.success === false ? 'Tool returned an error' : 'Recorded evidence'}{item.evidence_id ? ` · ${item.evidence_id}` : ''}</small></span><Status value={item.success === false ? 'failed' : 'observed'} /></button>{expanded === key && <pre className="evidence-data">{JSON.stringify(item, null, 2)}</pre>}</div>; })}</div>
    {!report && !investigation.evidence?.length && <Empty title="No report content" detail="The API returned no report text or evidence items." />}
  </Panel>;
}

function SignalFact({ label, value, mono }: { label: string; value: string; mono?: boolean }) { return <div className="signal-fact"><span>{label}</span><strong className={mono ? 'mono-cell' : ''}>{value}</strong></div>; }
function displayValue(value: unknown) { return value === null || value === undefined ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value); }
function TimelineItem({ title, timestamp, detail, tone }: { title: string; timestamp?: string; detail?: React.ReactNode; tone: string }) { return <div className={`timeline-row timeline-${tone}`}><span className="timeline-marker" /><div><strong>{title}</strong>{detail && <span className="timeline-detail">{detail}</span>}{timestamp && <time>{fullTime(timestamp)}</time>}</div></div>; }
function DetailValue({ label, value, children, mono }: { label: string; value?: string; children?: React.ReactNode; mono?: boolean }) { return <div className="detail-value"><span>{label}</span>{children || <strong className={mono ? 'mono-cell wrap-id' : ''}>{value}</strong>}</div>; }
