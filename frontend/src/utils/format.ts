export function relativeTime(value?: string | null): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

export function fullTime(value?: string | null): string {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'medium' });
}

export function elapsed(start?: string | null, end?: string | null): string {
  if (!start) return '—';
  const from = new Date(start).getTime();
  const to = end ? new Date(end).getTime() : Date.now();
  if (!Number.isFinite(from) || !Number.isFinite(to) || to < from) return '—';
  const seconds = Math.floor((to - from) / 1000);
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

export function titleCase(value: string): string {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function metricValue(value: number, metric: string): string {
  if (!Number.isFinite(value)) return 'Unavailable';
  if (metric === 'memory_usage') return value >= 1024 ? `${(value / 1024).toFixed(1)} GB` : `${value.toFixed(0)} MB`;
  if (metric === 'average_latency') return `${value.toFixed(value < 10 ? 2 : 0)} ms`;
  if (metric === 'cpu_usage') return `${value.toFixed(1)}%`;
  if (metric === 'http_error_rate') return `${value.toFixed(2)}/s`;
  if (metric === 'request_rate') return `${value.toFixed(2)}/s`;
  return value.toFixed(2);
}

export function metricSamples(data?: { result?: Array<{ metric?: Record<string, string>; value?: [number, string] }> }): Array<{ key: string; value: number }> {
  return data?.result?.map((series, index) => ({
    key: series.metric?.service_name || series.metric?.container_label_com_docker_compose_service || `series ${index + 1}`,
    value: Number(series.value?.[1]),
  })).filter((sample) => Number.isFinite(sample.value)) ?? [];
}

export function latestMetricValue(data?: { result?: Array<{ metric?: Record<string, string>; value?: [number, string] }> }, metric?: string): number | undefined {
  const values = metricSamples(data).map((sample) => sample.value);
  if (!values.length) return undefined;
  if (metric === 'cpu_usage') return Math.max(...values);
  if (metric === 'average_latency') return values.reduce((sum, value) => sum + value, 0) / values.length;
  return values.reduce((sum, value) => sum + value, 0);
}
