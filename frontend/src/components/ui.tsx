import { useEffect, useRef, type ReactNode } from 'react';
import { AlertCircle, Check, ChevronRight, CircleHelp, LoaderCircle, RefreshCw, X } from 'lucide-react';
import type { Severity } from '../types/api';
import { mapStatus } from '../utils/status';

export function PageTitle({ eyebrow, title, description, actions }: { eyebrow?: string; title: string; description?: string; actions?: ReactNode }) {
  return <div className="page-title"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{description && <p>{description}</p>}</div>{actions && <div className="page-actions">{actions}</div>}</div>;
}

export function Panel({ title, description, action, children, className = '' }: { title?: string; description?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={`panel ${className}`}><header className="panel-head">{title && <div><h2>{title}</h2>{description && <p>{description}</p>}</div>}{action && <div className="panel-action">{action}</div>}</header>{children}</section>;
}

export function Status({ value, dot = true }: { value?: string | null; dot?: boolean }) {
  const mapped = mapStatus(value);
  return <span className={`status status-${mapped.tone}`} data-status={mapped.key}>{dot && <i />}<span>{mapped.label}</span></span>;
}

export function SeverityBadge({ value }: { value: Severity }) { return <span className={`severity severity-${value}`}>{value}</span>; }

export function Button({ children, variant = 'secondary', className = '', ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'danger' | 'ghost' }) {
  return <button className={`button button-${variant} ${className}`} {...props}>{children}</button>;
}

export function IconButton({ label, children, className = '', ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return <button className={`icon-button ${className}`} aria-label={label} title={label} {...props}>{children}</button>;
}

export function Loading({ label = 'Loading live data…' }: { label?: string }) {
  return <div className="state-box"><LoaderCircle className="spin" size={17} /><span>{label}</span></div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className="state-box state-error"><AlertCircle size={17} /><span>{message}</span>{onRetry && <Button onClick={onRetry}><RefreshCw size={13} /> Retry</Button>}</div>;
}

export function Empty({ title, detail }: { title: string; detail?: string }) {
  return <div className="empty-state"><CircleHelp size={20} /><strong>{title}</strong>{detail && <span>{detail}</span>}</div>;
}

export function Modal({ title, description, children, onClose }: { title: string; description?: string; children: ReactNode; onClose: () => void }) {
  const dialog = useRef<HTMLElement>(null);
  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const panel = dialog.current;
    panel?.querySelector<HTMLElement>('input, button, textarea, select')?.focus();
    const handleKeys = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { onClose(); return; }
      if (event.key !== 'Tab' || !panel) return;
      const focusable = [...panel.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), a[href]')];
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', handleKeys);
    return () => { document.removeEventListener('keydown', handleKeys); previous?.focus(); };
  }, [onClose]);
  return <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <section className="modal" ref={dialog} role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <header className="modal-head"><div><h2 id="modal-title">{title}</h2>{description && <p>{description}</p>}</div><IconButton label="Close dialog" onClick={onClose}><X size={17} /></IconButton></header>{children}
    </section>
  </div>;
}

export function DataState({ isLoading, error, children, empty, hasData, onRetry }: { isLoading: boolean; error: unknown; children: ReactNode; empty?: ReactNode; hasData: boolean; onRetry?: () => void }) {
  if (isLoading && !hasData) return <Loading />;
  if (error && !hasData) return <ErrorState message={error instanceof Error ? error.message : 'Unable to load data.'} onRetry={onRetry} />;
  if (!hasData && empty) return empty;
  return <>{children}{error && hasData && <div className="stale-note"><AlertCircle size={13} /> Showing last available data. Refresh failed.</div>}</>;
}

export function LinkArrow() { return <ChevronRight size={14} className="link-arrow" />; }
export function CheckMark() { return <Check size={15} />; }
