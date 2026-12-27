import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Clock3, Command, ShieldCheck, ShieldX, TriangleAlert } from 'lucide-react';
import { useRemediation, useRemediationMutation, useRemediations } from '../hooks/queries';
import { Button, DataState, Empty, ErrorState, Modal, PageTitle, Panel, SeverityBadge, Status } from '../components/ui';
import { elapsed, fullTime, relativeTime, titleCase } from '../utils/format';
import type { Remediation } from '../types/api';
import { isPublicDemo } from '../config';

interface Decision { remediation: Remediation; action: 'approve' | 'reject' }

export default function RemediationPage() {
  const { id } = useParams();
  return id ? <RemediationDetail id={id} /> : <RemediationWorkspace />;
}

function RemediationWorkspace() {
  const query = useRemediations();
  const [decision, setDecision] = useState<Decision | null>(null);
  const [operator, setOperator] = useState('');
  const [reason, setReason] = useState('');
  const approve = useRemediationMutation('approve');
  const reject = useRemediationMutation('reject');
  const activeMutation = decision?.action === 'reject' ? reject : approve;
  const pending = query.data?.remediations.filter((item) => item.status === 'pending_approval') ?? [];
  const history = query.data?.remediations.filter((item) => item.status !== 'pending_approval') ?? [];

  async function submitDecision(event: React.FormEvent) {
    event.preventDefault();
    if (!decision || !operator.trim() || (decision.action === 'reject' && !reason.trim()) || activeMutation.isPending) return;
    try {
      await activeMutation.mutateAsync({ id: decision.remediation.remediation_id, operator: operator.trim(), reason: reason.trim() });
      setDecision(null); setOperator(''); setReason('');
    } catch { /* Mutation error stays in the confirmation dialog. */ }
  }

  return <>
    <PageTitle eyebrow="HUMAN-APPROVED RECOVERY" title="Remediation" description="Review controlled proposals and their execution and verification records." />
    <div className="remediation-notice"><ShieldCheck size={17} /><div><strong>Operator approval is required</strong><span>The frontend never executes Docker commands. Names entered here are self-reported and are not authenticated identities.</span></div></div>
    <Panel title="Pending approvals" description="Each proposal is tied to an incident and expires under backend policy" action={<span className="count-chip">{pending.length} pending</span>}>
      <DataState isLoading={query.isLoading} error={query.error} hasData={Boolean(query.data)} empty={<Empty title="No remediation records" detail="The API has not returned remediation history." />} onRetry={() => void query.refetch()}>
        {pending.length ? <div className="approval-list">{pending.map((item) => <ApprovalCard key={item.remediation_id} item={item} onDecide={(action) => setDecision({ remediation: item, action })} disabled={approve.isPending || reject.isPending} readOnly={isPublicDemo} />)}</div> : <Empty title="No pending approvals" detail="Pending proposals will appear here. No action is taken automatically." />}
      </DataState>
    </Panel>
    <Panel title="Remediation history" description="Execution and verification records returned by the API">
      {history.length ? <div className="table-wrap"><table><thead><tr><th>Service / action</th><th>Severity</th><th>Status</th><th>Created</th><th>Operator</th><th>Linked incident</th><th /></tr></thead><tbody>{history.sort((a, b) => b.created_at.localeCompare(a.created_at)).map((item) => <tr key={item.remediation_id}><td><Link className="table-primary-link" to={`/remediation/${item.remediation_id}`}>{item.service}</Link><small className="table-sub">{titleCase(item.action)}</small></td><td><SeverityBadge value={item.severity} /></td><td><Status value={item.status} /></td><td title={fullTime(item.created_at)}>{relativeTime(item.created_at)}</td><td>{item.approved_by || item.rejected_by || '—'}</td><td><Link className="mono-cell table-link" to={`/incidents/${item.incident_id}`}>{item.incident_id.slice(0, 8)}</Link></td><td><Link className="row-arrow" aria-label="Open remediation" to={`/remediation/${item.remediation_id}`}>→</Link></td></tr>)}</tbody></table></div> : <Empty title="No historical remediation records" detail="Completed, rejected, expired, and failed records will be retained here." />}
    </Panel>
    {decision && <Modal title={decision.action === 'approve' ? 'Approve remediation' : 'Reject remediation'} description={`${decision.remediation.service} · ${titleCase(decision.remediation.action)} · ${decision.remediation.remediation_id}`} onClose={() => { if (!activeMutation.isPending) setDecision(null); }}>
      <div className="decision-summary"><SeverityBadge value={decision.remediation.severity} /><Status value={decision.remediation.status} /><p>{decision.remediation.reason}</p><span><strong>Linked incident:</strong> <Link to={`/incidents/${decision.remediation.incident_id}`} onClick={() => setDecision(null)}>{decision.remediation.incident_id}</Link></span></div>
      <form className="decision-form" onSubmit={submitDecision}><label className="field-label" htmlFor="operator-name">Operator name <em>self-reported</em></label><input id="operator-name" autoFocus maxLength={120} required value={operator} onChange={(event) => setOperator(event.target.value)} placeholder="Enter your name" />
        {decision.action === 'reject' && <><label className="field-label" htmlFor="rejection-reason">Rejection reason</label><textarea id="rejection-reason" maxLength={1000} required rows={3} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Explain why this proposal is rejected" /></>}
        {activeMutation.error instanceof Error && <div className="form-error" role="alert">{activeMutation.error.message}{'status' in activeMutation.error && activeMutation.error.status === 409 ? ' The current records were refreshed; review the latest state before trying again.' : ''}</div>}
        <div className="decision-caution"><TriangleAlert size={14} />{decision.action === 'approve' ? 'This records human approval and allows the backend to run its fixed, allowlisted action after revalidation.' : 'This records a rejection. The rejected action will not execute.'}</div>
        <div className="modal-actions"><Button type="button" onClick={() => setDecision(null)} disabled={activeMutation.isPending}>Cancel</Button><Button type="submit" variant={decision.action === 'approve' ? 'primary' : 'danger'} disabled={!operator.trim() || (decision.action === 'reject' && !reason.trim()) || activeMutation.isPending}>{activeMutation.isPending ? 'Submitting…' : decision.action === 'approve' ? <><Check size={14} /> Confirm approval</> : <><ShieldX size={14} /> Confirm rejection</>}</Button></div>
      </form>
    </Modal>}
  </>;
}

function ApprovalCard({ item, onDecide, disabled, readOnly }: { item: Remediation; onDecide: (action: 'approve' | 'reject') => void; disabled: boolean; readOnly: boolean }) {
  return <article className="approval-card"><div className="approval-main"><div className="approval-head"><div><span className="approval-service">{item.service}</span><span className="approval-action">{titleCase(item.action)}</span></div><SeverityBadge value={item.severity} /></div><p>{item.reason}</p><div className="approval-meta"><span><Clock3 size={12} /> Proposed {relativeTime(item.created_at)}</span><Link to={`/incidents/${item.incident_id}`}>Incident {item.incident_id.slice(0, 8)} →</Link>{item.investigation_id && <Link to={`/investigations/${item.investigation_id}`}>Investigation →</Link>}</div></div>{!readOnly && <div className="approval-actions"><Button variant="primary" disabled={disabled} onClick={() => onDecide('approve')}><Check size={13} /> Approve</Button><Button variant="secondary" disabled={disabled} onClick={() => onDecide('reject')}><ShieldX size={13} /> Reject</Button></div>}</article>;
}

function RemediationDetail({ id }: { id: string }) {
  const query = useRemediation(id);
  const item = query.data;
  if (query.isLoading) return <ErrorState message="Loading remediation record…" />;
  if (!item) return <><PageTitle title="Remediation unavailable" /><ErrorState message={query.error instanceof Error ? query.error.message : 'Remediation record was not found.'} onRetry={() => void query.refetch()} /></>;
  const executed = item.execution_result;
  return <>
    <Link className="back-link" to="/remediation"><ArrowLeft size={14} /> Remediation history</Link>
    <PageTitle eyebrow={`REMEDIATION · ${item.remediation_id}`} title={`${item.service} · ${titleCase(item.action)}`} description={item.reason} actions={<><SeverityBadge value={item.severity} /><Status value={item.status} /></>} />
    <div className="detail-grid"><div className="detail-main">
      <Panel title="Recovery timeline" description="Events are shown only when their timestamps are present in the API record"><Timeline title="Proposal created" time={item.created_at} detail="Proposal retained in remediation history" tone="blue" />{item.approved_at && <Timeline title="Approved" time={item.approved_at} detail={`Operator: ${item.approved_by || 'not recorded'}`} tone="green" />}{item.rejected_at && <Timeline title="Rejected" time={item.rejected_at} detail={`${item.rejected_by || 'Operator not recorded'}${item.rejection_reason ? ` · ${item.rejection_reason}` : ''}`} tone="red" />}{item.execution_started_at && <Timeline title="Execution started" time={item.execution_started_at} tone="amber" />}{item.execution_completed_at && <Timeline title="Command completed" time={item.execution_completed_at} detail={elapsed(item.execution_started_at, item.execution_completed_at)} tone={executed?.success ? 'green' : 'red'} />}{item.completed_at && <Timeline title={titleCase(item.status)} time={item.completed_at} detail={item.error || item.verification_result?.message} tone={item.status === 'succeeded' ? 'green' : 'red'} />}</Panel>
      <Panel title="Command execution" description="Only command data returned by the backend is displayed">{executed ? <><div className="command-block"><div><Command size={13} /> Executed command <span>backend result</span></div><code>{executed.command?.join(' ') || 'Command not included in the execution result.'}</code></div><div className="execution-grid"><Fact label="Return code" value={executed.return_code === undefined ? 'Unavailable' : String(executed.return_code)} /><Fact label="Duration" value={executed.duration_seconds === undefined ? 'Unavailable' : `${executed.duration_seconds}s`} /><Fact label="Result" value={executed.success === undefined ? 'Unknown' : executed.success ? 'Command succeeded' : 'Command failed'} /></div>{executed.stdout && <Output title="Standard output" value={executed.stdout} />}{executed.stderr && <Output title="Standard error" value={executed.stderr} />}{executed.message && <div className="detail-warning">{executed.message}</div>}</> : <Empty title="No execution result" detail="This record has no command execution details. It may be pending, rejected, or expired." />}</Panel>
      <Panel title="Recovery verification" description="A command result and service recovery are distinct from application business-flow verification">{item.verification_result ? <div className="verification-result"><Status value={item.verification_result.success ? 'succeeded' : 'verification_failed'} /><strong>{item.verification_result.message || 'No verification summary returned.'}</strong><pre className="evidence-data">{JSON.stringify(item.verification_result, null, 2)}</pre></div> : <Empty title="Verification not recorded" detail="No recovery verification result is present in the API record." />}</Panel>
    </div><aside className="detail-aside"><Panel title="Remediation state"><Fact label="Current status" value={titleCase(item.status)} /><Fact label="Created" value={fullTime(item.created_at)} /><Fact label="Approved by" value={item.approved_by || '—'} /><Fact label="Linked incident" value={item.incident_id} mono /><Link className="button button-secondary full-button" to={`/incidents/${item.incident_id}`}>Open linked incident</Link></Panel>{item.error && <Panel title="Recorded error"><div className="detail-warning">{item.error}</div></Panel>}</aside></div>
  </>;
}

function Timeline({ title, time, detail, tone }: { title: string; time: string; detail?: string; tone: string }) { return <div className={`timeline-row timeline-${tone}`}><span className="timeline-marker" /><div><strong>{title}</strong>{detail && <span className="timeline-detail">{detail}</span>}<time>{fullTime(time)}</time></div></div>; }
function Fact({ label, value, mono }: { label: string; value: string; mono?: boolean }) { return <div className="detail-value"><span>{label}</span><strong className={mono ? 'mono-cell wrap-id' : ''}>{value}</strong></div>; }
function Output({ title, value }: { title: string; value: string }) { return <div className="output-block"><span>{title}</span><pre>{value}</pre></div>; }
