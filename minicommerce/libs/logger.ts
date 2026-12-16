

import { trace } from "@opentelemetry/api";

type LogLevel = "info" | "warn" | "error";

export function log(
  level: LogLevel,
  message: string,
  fields: Record<string, unknown> = {},
): void {
  const spanContext = trace.getActiveSpan()?.spanContext();

  const entry = {
    ...fields,
    timestamp: new Date().toISOString(),
    level,
    service: process.env.SERVICE || "unknown-service",
    message,
    traceId: spanContext?.traceId,
    spanId: spanContext?.spanId,
  };

  const output = JSON.stringify(entry);

  if (level === "error") {
    console.error(output);
  } else if (level === "warn") {
    console.warn(output);
  } else {
    console.log(output);
  }
}
