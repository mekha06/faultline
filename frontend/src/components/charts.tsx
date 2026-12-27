import { useEffect, useMemo, useRef, useState } from 'react';
import { Activity, Cpu, Gauge, MemoryStick, Radio, TrendingUp } from 'lucide-react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useMetric } from '../hooks/queries';
import { latestMetricValue, metricSamples, metricValue } from '../utils/format';
import { Empty, Loading, Panel, Status } from './ui';

export const METRIC_OPTIONS = [
  { key: 'cpu_usage', label: 'CPU', unit: '%', icon: Cpu, color: '#38bdf8' },
  { key: 'memory_usage', label: 'Memory', unit: 'MB', icon: MemoryStick, color: '#2dd4bf' },
  { key: 'average_latency', label: 'Latency', unit: 'ms', icon: Gauge, color: '#a78bfa' },
  { key: 'request_rate', label: 'Request rate', unit: '/s', icon: Activity, color: '#22c55e' },
  { key: 'http_error_rate', label: 'Errors', unit: '/s', icon: TrendingUp, color: '#f59e0b' },
  { key: 'telemetry_availability', label: 'Telemetry', unit: '', icon: Radio, color: '#38bdf8' },
] as const;

export function MetricTile({ metric, service = 'all', label, icon }: { metric: string; service?: string; label: string; icon: React.ElementType }) {
  const query = useMetric(metric, service);
  const Icon = icon;
  const samples = metricSamples(query.data?.data);
  const value = latestMetricValue(query.data?.data, metric);
  const summary = value === undefined && samples.length > 1 ? `${samples.length} services` : value === undefined ? 'Unavailable' : metricValue(value, metric);
  return <div className="metric-tile">
    <div className="metric-label"><span>{label}</span><Icon size={15} /></div>
    {query.isLoading ? <span className="metric-value metric-loading">···</span> : <strong className="metric-value">{summary}</strong>}
    <span className="metric-foot">{query.isError ? 'Telemetry unavailable' : samples.length === 0 ? 'Unavailable · no sample returned' : samples.length > 1 && metric === 'average_latency' ? 'Mean of service averages' : samples.length > 1 && metric === 'cpu_usage' ? 'Peak service sample' : `Live · ${service === 'all' ? 'all services' : service}`}</span>
  </div>;
}

type Point = { at: number; [service: string]: number };
export function TelemetryPanel({ service = 'all' }: { service?: string }) {
  const [metric, setMetric] = useState<(typeof METRIC_OPTIONS)[number]['key']>('cpu_usage');
  const query = useMetric(metric, service);
  const [points, setPoints] = useState<Point[]>([]);
  const seen = useRef(0);
  const option = METRIC_OPTIONS.find((item) => item.key === metric)!;
  const samples = metricSamples(query.data?.data);
  const value = latestMetricValue(query.data?.data, metric);

  useEffect(() => {
    if (!query.data || query.dataUpdatedAt === seen.current) return;
    seen.current = query.dataUpdatedAt;
    const next = metricSamples(query.data.data);
    if (next.length) setPoints((previous) => [...previous, { at: Date.now(), ...Object.fromEntries(next.map((sample) => [sample.key, sample.value])) }].slice(-36));
  }, [query.data, query.dataUpdatedAt]);

  const chartData = useMemo(() => points.map((point) => ({ ...point, time: new Date(point.at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) })), [points]);
  const seriesNames = [...new Set(points.flatMap((point) => Object.keys(point).filter((key) => key !== 'at')))];
  const Icon = option.icon;
  return <Panel className="telemetry-panel" title="Telemetry" description="Prometheus instant queries · browser session samples only" action={<div className="select-wrap"><select aria-label="Telemetry metric" value={metric} onChange={(event) => { setMetric(event.target.value as typeof metric); setPoints([]); seen.current = 0; }}>{METRIC_OPTIONS.map((item) => <option value={item.key} key={item.key}>{item.label}</option>)}</select></div>}>
    <div className="telemetry-summary"><div className="telemetry-current"><span className="metric-icon" style={{ color: option.color }}><Icon size={18} /></span><div><strong>{value === undefined ? samples.length > 1 ? `${samples.length} service series` : 'Unavailable' : metricValue(value, metric)}</strong><span>{option.label} · {service === 'all' ? metric === 'average_latency' ? 'mean of service averages' : metric === 'cpu_usage' ? 'peak service sample' : 'all services' : service}</span></div></div><Status value={query.isError ? 'unavailable' : samples.length ? 'live' : query.data ? 'unavailable' : 'waiting'} /></div>
    <div className="chart-area">{query.isLoading && !query.data ? <Loading label="Querying Prometheus…" /> : !chartData.length ? <Empty title="No telemetry samples" detail={query.isError ? 'Prometheus is unavailable for this query.' : 'A chart appears when the API returns a sample.'} /> : <ResponsiveContainer width="100%" height="100%"><LineChart data={chartData} margin={{ top: 12, right: 8, bottom: 0, left: 0 }}>
      <CartesianGrid stroke="#252d37" strokeDasharray="2 5" vertical={false} />
      <XAxis dataKey="time" tick={{ fill: '#687482', fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={28} />
      <YAxis width={40} tick={{ fill: '#687482', fontSize: 10 }} tickLine={false} axisLine={false} />
      <Tooltip contentStyle={{ background: '#10151d', border: '1px solid #2a313c', borderRadius: 3, fontSize: 11 }} labelStyle={{ color: '#8b949e' }} formatter={(raw, name) => [metricValue(Number(raw), metric), String(name)]} />
      {seriesNames.map((name, index) => <Line key={name} type="monotone" dataKey={name} name={name} stroke={seriesNames.length === 1 ? option.color : ['#38bdf8', '#2dd4bf', '#a78bfa', '#22c55e', '#f59e0b'][index % 5]} strokeWidth={1.6} dot={false} activeDot={{ r: 3, stroke: '#0d1117', strokeWidth: 2 }} isAnimationActive={false} connectNulls={false} />)}
    </LineChart></ResponsiveContainer>}</div>
    <footer className="chart-footer"><span>Session window · {points.length} actual query samples</span><span>Updated {query.dataUpdatedAt ? new Date(query.dataUpdatedAt).toLocaleTimeString() : '—'}</span></footer>
  </Panel>;
}
