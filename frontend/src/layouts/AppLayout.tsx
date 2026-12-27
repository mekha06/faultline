import { useEffect, useMemo, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { Bell, ChevronLeft, ChevronRight, CircleDot, Clock3, Command, Database, History, LayoutDashboard, Menu, Network, Radar, RefreshCw, ShieldCheck, Sparkles } from 'lucide-react';
import { useIsFetching, useQueryClient } from '@tanstack/react-query';
import { useHealth, useMonitor, useRemediations } from '../hooks/queries';
import { keys } from '../hooks/queries';
import { IconButton, Status } from '../components/ui';
import { isPublicDemo } from '../config';

const navItems = [
  { label: 'Overview', to: '/', icon: LayoutDashboard, end: true },
  { label: 'Infrastructure', to: '/infrastructure', icon: Network },
  { label: 'Incidents', to: '/incidents', icon: Bell, badge: 'incidents' },
  { label: 'AI Investigation', to: '/investigations', icon: Sparkles },
  { label: 'Remediation', to: '/remediation', icon: ShieldCheck, badge: 'remediations' },
  { label: 'Activity & History', to: '/activity', icon: History },
];

const titles: Record<string, string> = {
  '/': 'Overview', '/infrastructure': 'Infrastructure', '/incidents': 'Incidents', '/investigations': 'AI Investigation', '/remediation': 'Remediation', '/activity': 'Activity & History',
};

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const client = useQueryClient();
  const health = useHealth();
  const monitor = useMonitor();
  const remediations = useRemediations();
  const [lastRefresh, setLastRefresh] = useState<number | null>(null);
  const fetching = useIsFetching();
  useEffect(() => client.getQueryCache().subscribe((event) => {
    if (event.type === 'updated' && event.action.type === 'success') setLastRefresh(event.query.state.dataUpdatedAt);
  }), [client]);
  const pendingCount = remediations.data?.remediations.filter((item) => item.status === 'pending_approval').length ?? 0;
  const title = useMemo(() => {
    if (location.pathname.startsWith('/incidents/')) return 'Incident detail';
    if (location.pathname.startsWith('/investigations/')) return 'Investigation report';
    if (location.pathname.startsWith('/remediation/')) return 'Remediation detail';
    return titles[location.pathname] ?? 'NetSentinel';
  }, [location.pathname]);
  const refresh = () => void Promise.all([
    client.invalidateQueries({ queryKey: keys.health }), client.invalidateQueries({ queryKey: keys.monitor }),
    client.invalidateQueries({ queryKey: keys.infra }), client.invalidateQueries({ queryKey: keys.incidents }),
    client.invalidateQueries({ queryKey: keys.remediations }), client.invalidateQueries({ queryKey: keys.investigations }),
  ]);

  return <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
    {mobileOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
    <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`}>
      <div className="brand"><div className="brand-mark"><Radar size={20} strokeWidth={1.7} /></div><div className="brand-copy"><strong>NetSentinel</strong><span>INFRASTRUCTURE INTELLIGENCE</span></div><IconButton className="collapse-btn" label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed((value) => !value)}>{collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}</IconButton></div>
      <div className="workspace-selector"><span className="workspace-dot" /><div className="brand-copy"><strong>Local environment</strong><span>netsentinel · localhost</span></div><ChevronRight size={14} /></div>
      <div className="nav-label">WORKSPACE</div>
      <nav className="primary-nav" aria-label="Main navigation">
        {navItems.map(({ label, to, icon: Icon, end, badge }) => <NavLink key={to} to={to} end={end} title={collapsed ? label : undefined} onClick={() => setMobileOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
          <Icon size={17} strokeWidth={1.8} /><span className="nav-text">{label}</span>{badge === 'remediations' && pendingCount > 0 && <span className="nav-badge">{pendingCount}</span>}{badge === 'incidents' && monitor.data?.active_incidents ? <span className="nav-badge nav-badge-red">{monitor.data.active_incidents}</span> : null}
        </NavLink>)}
      </nav>
      <div className="sidebar-bottom"><div className="sidebar-health"><span className={`health-pulse ${health.isError ? 'offline' : ''}`} /><div className="brand-copy"><strong>{health.isError ? 'API disconnected' : 'Local stack'}</strong><span>{health.data?.engine.available ? 'All systems reachable' : 'Checking services'}</span></div></div><div className="sidebar-version"><Command size={12} /> Stage 6 · v0.6</div></div>
    </aside>

    <main className="main-shell">
      <header className="topbar"><div className="topbar-left"><IconButton className="mobile-menu" label="Open navigation" onClick={() => setMobileOpen(true)}><Menu size={18} /></IconButton><div><div className="breadcrumb"><span>NETSENTINEL</span><ChevronRight size={12} /><strong>{title.toUpperCase()}</strong></div><span className="topbar-page-title">{title}</span></div></div>
        <div className="topbar-right">{isPublicDemo && <span className="public-demo-badge" role="status">Public Demo — Read Only</span>}<div className="connection-pill" title={health.isError ? health.error.message : 'NestJS API is reachable'}><span className={`connection-dot ${health.isError ? 'offline' : ''}`} />API <span className="connection-state">{health.isError ? 'offline' : 'online'}</span></div><div className="connection-pill engine-pill" title={health.data?.engine.available ? 'AI engine reachable' : health.isError ? 'API unavailable' : 'AI engine unavailable'}><span className={`connection-dot ${health.data?.engine.available ? '' : 'offline'}`} />AI engine <span className="connection-state">{health.data?.engine.available ? 'online' : 'offline'}</span></div><div className="monitor-top-status"><CircleDot size={14} className={monitor.data?.running ? 'text-green' : 'text-muted'} /><span>{monitor.data?.running ? 'Monitoring' : 'Monitor stopped'}</span></div><span className="topbar-divider" /><span className="refresh-label"><Clock3 size={13} />{lastRefresh ? `Refresh ${new Date(lastRefresh).toLocaleTimeString()}` : 'Not refreshed'}</span><IconButton label="Refresh dashboard data" onClick={refresh} disabled={fetching > 0}><RefreshCw size={15} className={fetching > 0 ? 'spin' : ''} /></IconButton></div>
      </header>
      <div className="page-content"><Outlet /></div>
      <footer className="app-footer"><span><Database size={12} /> Data from configured local services</span><span>{isPublicDemo ? 'Full interactive remediation is demonstrated in the accompanying video.' : <>Operator names are self-reported <span className="footer-sep">·</span> {monitor.data?.remediation_enabled ? <Status value="controlled remediation enabled" /> : <Status value="remediation disabled" />}</>}</span></footer>
    </main>
  </div>;
}
