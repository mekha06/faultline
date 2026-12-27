import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ArrowLeft, ChevronRight, Clock3, FileText, Layers3, Search, Sparkles, Wrench } from 'lucide-react';
import { useInvestigation, useInvestigationMutation, useInvestigations } from '../hooks/queries';
import { Button, DataState, Empty, ErrorState, PageTitle, Panel, Status } from '../components/ui';
import { elapsed, fullTime, relativeTime, titleCase } from '../utils/format';
import type { Evidence } from '../types/api';
import { isPublicDemo } from '../config';

const suggestions = [
  'What changed in the most recent service health signals?',
  'Review recent latency and error telemetry for a service.',
  'Summarize the latest incident evidence and open questions.',
];

export default function InvestigationsPage() {
  const { id } = useParams();
  return id ? <InvestigationDetail id={id} /> : <InvestigationWorkspace />;
}

function InvestigationWorkspace() {
  const [query, setQuery] = useState('');
  const mutation = useInvestigationMutation();
  const history = useInvestigations();
  const navigate = useNavigate();
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const value = query.trim();
    if (!value || mutation.isPending) return;
    try {
      const result = await mutation.mutateAsync(value);
      setQuery('');
      navigate(`/investigations/${result.investigation_id}`);
    } catch { /* Mutation error is rendered from TanStack Query. */ }
  };
  return <>
    <PageTitle eyebrow="AI OPERATIONS" title="AI Investigation" description="Ask the engine to inspect available operational evidence. Results arrive asynchronously." />
    <div className="investigation-workspace-grid"><div>
      {!isPublicDemo && <Panel className="investigation-composer" title="Start an investigation" description="Use a specific operational question. Reports and evidence come from the configured AI engine tools.">
        <form onSubmit={submit}><label className="field-label" htmlFor="investigation-query">Investigation query</label><textarea id="investigation-query" maxLength={4000} rows={4} placeholder="Describe the service or signal you want investigated…" value={query} onChange={(event) => setQuery(event.target.value)} />
          <div className="composer-footer"><span>{query.length} / 4000</span><Button type="submit" variant="primary" disabled={!query.trim() || mutation.isPending}><Sparkles size={14} />{mutation.isPending ? 'Submitting…' : 'Submit investigation'}</Button></div>
          {mutation.error instanceof Error && <div className="form-error" role="alert">{mutation.error.message}</div>}
          {mutation.data && <div className="accepted-note"><Clock3 size={14} /> Accepted with HTTP 202. The report is processing asynchronously.</div>}
        </form>
        <div className="suggestion-block"><span className="field-label">Suggested questions</span><div className="suggestion-list">{suggestions.map((item) => <button key={item} className="suggestion-chip" type="button" onClick={() => setQuery(item)}><Search size={12} />{item}</button>)}</div></div>
      </Panel>}
      <Panel title="Investigation history" description="Persisted engine reports and current process jobs" action={<span className="polling-label"><span className="live-dot" />Auto refresh</span>}>
        <DataState isLoading={history.isLoading} error={history.error} hasData={Boolean(history.data)} empty={<Empty title="No investigation history" detail="Submitted investigations will be listed here." />} onRetry={() => void history.refetch()}>
          {history.data?.investigations.length ? <div className="investigation-history">{history.data.investigations.map((item) => <Link to={`/investigations/${item.investigation_id}`} className="investigation-history-row" key={item.investigation_id}><span className="investigation-history-icon"><FileText size={15} /></span><span className="history-main"><strong>{item.query}</strong><small><code>{item.investigation_id}</code> · created {relativeTime(item.created_at)}</small></span><span className="history-time">{item.completed_at ? elapsed(item.started_at || item.created_at, item.completed_at) : item.started_at ? elapsed(item.started_at) : '—'}</span><Status value={item.status} /><ChevronRight size={15} className="text-muted" /></Link>)}</div> : <Empty title="No investigation history" detail="Submitted investigations will be listed here." />}
        </DataState>
      </Panel>
    </div><aside className="investigation-aside"><Panel title="How this works"><div className="process-list"><ProcessStep number="01" icon={<Search size={14} />} title="Submit a question" copy="Queries are sent to the local AI engine." /><ProcessStep number="02" icon={<Wrench size={14} />} title="Tools gather evidence" copy="Tool results and errors are recorded with the report." /><ProcessStep number="03" icon={<FileText size={14} />} title="Review the report" copy="AI statements are hypotheses until supported by observations." /></div></Panel><Panel title="Runtime information"><div className="detail-value"><span>Submission response</span><strong>HTTP 202 Accepted</strong></div><div className="detail-value"><span>Query limits</span><strong>1–4000 characters</strong></div><div className="detail-value"><span>Execution</span><strong>Asynchronous</strong></div><div className="detail-value"><span>Evidence record</span><strong>Available after submission</strong></div></Panel></aside></div>
  </>;
}

function InvestigationDetail({ id }: { id: string }) {
  const query = useInvestigation(id);
  const job = query.data;
  if (query.isLoading) return <><PageTitle title="Investigation report" /><ErrorState message="Loading investigation status…" /></>;
  if (!job || query.error) return <><PageTitle title="Investigation unavailable" /><ErrorState message={query.error instanceof Error ? query.error.message : 'Investigation record was not found.'} onRetry={() => void query.refetch()} /></>;
  const report = job.report || job.final_report;
  return <>
    <Link className="back-link" to="/investigations"><ArrowLeft size={14} /> Investigation history</Link>
    <PageTitle eyebrow={`INVESTIGATION · ${job.investigation_id}`} title="Investigation report" description={job.query} actions={<Status value={job.status} />} />
    {['queued', 'running', 'investigating'].includes(job.status) && <div className="accepted-note"><Clock3 size={14} /> Accepted and still processing. Status refreshes every 2.5 seconds.</div>}
    {job.error && <div className="inline-alert"><span>{job.error}</span></div>}
    <div className="report-meta-grid"><ReportMeta icon={<Clock3 size={14} />} label="Created" value={fullTime(job.created_at)} /><ReportMeta icon={<Clock3 size={14} />} label="Duration" value={elapsed(job.started_at || job.created_at, job.completed_at)} /><ReportMeta icon={<Layers3 size={14} />} label="Model rounds" value={job.model_rounds === undefined || job.model_rounds === null ? 'Unavailable' : String(job.model_rounds)} /><ReportMeta icon={<Wrench size={14} />} label="Tool calls" value={job.tool_calls === undefined || job.tool_calls === null ? 'Unavailable' : String(job.tool_calls)} /></div>
    <Panel title="Investigation report" description={job.termination_reason ? `Termination: ${titleCase(job.termination_reason)}` : 'Report content returned by the AI engine'}>
      {report ? <div className="markdown-body"><ReactMarkdown remarkPlugins={[remarkGfm]}>{report}</ReactMarkdown></div> : <Empty title={job.status === 'failed' ? 'Investigation failed' : 'Report is not available yet'} detail={job.status === 'failed' ? job.error || 'No report content was returned.' : 'This asynchronous report has not completed.'} />}
    </Panel>
    <Panel title="Evidence" description={`${job.evidence?.length ?? 0} evidence records returned by the engine`}>
      {job.evidence?.length ? <EvidenceList evidence={job.evidence} /> : <Empty title="No evidence records" detail="The investigation response contains no evidence items." />}
    </Panel>
    <Panel title="Record details"><div className="signal-grid"><ReportFact label="Investigation ID" value={job.investigation_id} /><ReportFact label="Started" value={fullTime(job.started_at)} /><ReportFact label="Completed" value={fullTime(job.completed_at)} /><ReportFact label="Status" value={titleCase(job.status)} /></div></Panel>
    {job.limitations !== undefined && job.limitations !== null && <Panel title="Recorded limitations" description="Limitations returned with the persisted report"><pre className="evidence-data">{typeof job.limitations === 'string' ? job.limitations : JSON.stringify(job.limitations, null, 2)}</pre></Panel>}
  </>;
}

function EvidenceList({ evidence }: { evidence: Evidence[] }) { const [open, setOpen] = useState<string | null>(null); return <div className="evidence-list">{evidence.map((item, index) => { const key = item.evidence_id || `${item.source || item.tool || 'record'}-${index}`; return <div className="evidence-card" key={key}><button className="evidence-toggle" onClick={() => setOpen(open === key ? null : key)}><span className="evidence-number">{String(index + 1).padStart(2, '0')}</span><span><strong>{String(item.tool || item.source || 'Evidence item')}</strong><small>{item.evidence_id || 'Evidence record'}</small></span><Status value={item.success === false ? 'failed' : item.success === true ? 'observed' : 'recorded'} /><ChevronRight size={14} className={open === key ? 'rotate-90' : ''} /></button>{open === key && <pre className="evidence-data">{JSON.stringify(item, null, 2)}</pre>}</div>; })}</div>; }
function ProcessStep({ number, icon, title, copy }: { number: string; icon: React.ReactNode; title: string; copy: string }) { return <div className="process-step"><span className="process-number">{number}</span><span className="process-icon">{icon}</span><div><strong>{title}</strong><span>{copy}</span></div></div>; }
function ReportMeta({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) { return <div className="report-meta"><span>{icon}{label}</span><strong>{value}</strong></div>; }
function ReportFact({ label, value }: { label: string; value: string }) { return <div className="signal-fact"><span>{label}</span><strong className="mono-cell">{value}</strong></div>; }
