import { trace, context } from "@opentelemetry/api";
import { IncomingMessage, ServerResponse } from "node:http";
import { log } from "./logger";

export function requestLogger(
  req: IncomingMessage,
  res: ServerResponse,
  next: () => void,
): void {
  const startTime = process.hrtime.bigint();
  const requestContext = context.active();

  const path = (req.url || "/").split("?")[0];

  // Avoid logging routine health checks.
  if (path === "/health" || path === "/ready") {
    next();
    return;
  }

  res.once("finish", () => {
    const durationMs = Number(process.hrtime.bigint() - startTime) / 1e6;

    const statusCode = res.statusCode;

    const level =
      statusCode >= 500 ? "error" : statusCode >= 400 ? "warn" : "info";

    context.with(requestContext, () => {
      log(level, "HTTP request completed", {
        method: req.method,
        path,
        statusCode,
        durationMs: Number(durationMs.toFixed(2)),
      });
    });
  });

  next();
}
