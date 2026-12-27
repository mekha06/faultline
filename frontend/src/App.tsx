import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { LoaderCircle } from 'lucide-react';
import AppLayout from './layouts/AppLayout';
const OverviewPage = lazy(() => import('./pages/OverviewPage'));
const InfrastructurePage = lazy(() => import('./pages/InfrastructurePage'));
const IncidentsPage = lazy(() => import('./pages/IncidentsPage'));
const InvestigationsPage = lazy(() => import('./pages/InvestigationsPage'));
const RemediationPage = lazy(() => import('./pages/RemediationPage'));
const ActivityPage = lazy(() => import('./pages/ActivityPage'));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 2500, refetchOnWindowFocus: true, retry: false },
    mutations: { retry: false },
  },
});

export default function App() {
  return <QueryClientProvider client={queryClient}><BrowserRouter><Suspense fallback={<div className="route-loading"><LoaderCircle size={18} className="spin" /> Loading dashboard page…</div>}><Routes><Route element={<AppLayout />}>
    <Route index element={<OverviewPage />} />
    <Route path="infrastructure" element={<InfrastructurePage />} />
    <Route path="incidents" element={<IncidentsPage />} />
    <Route path="incidents/:id" element={<IncidentsPage />} />
    <Route path="investigations" element={<InvestigationsPage />} />
    <Route path="investigations/:id" element={<InvestigationsPage />} />
    <Route path="remediation" element={<RemediationPage />} />
    <Route path="remediation/:id" element={<RemediationPage />} />
    <Route path="activity" element={<ActivityPage />} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Route></Routes></Suspense></BrowserRouter></QueryClientProvider>;
}
