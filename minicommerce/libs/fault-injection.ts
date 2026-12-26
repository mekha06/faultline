import { readFile } from "node:fs/promises";
import { IncomingMessage, ServerResponse } from "node:http";
import { setTimeout as sleep } from "node:timers/promises";
import { log } from "./logger";

const FAULT_FILE = "/tmp/netsentinel-fault.json";
const MAX_DELAY_MS = 3000;

interface BaseFault {
  expiresAt: number;
  path?: string;
  method?: string;
}

interface LatencyFault extends BaseFault {
  type: "latency";
  delayMs: number;
}

interface HttpErrorFault extends BaseFault {
  type: "http_error";
  statusCode: 500;
}

type Fault = LatencyFault | HttpErrorFault;

async function getActiveFault(): Promise<Fault | null> {
  if (process.env.FAULT_INJECTION_ENABLED !== "true") {
    return null;
  }

  try {
    const raw = await readFile(FAULT_FILE, "utf8");
    const fault = JSON.parse(raw);

    if (!fault || typeof fault !== "object") {
      return null;
    }

    if (!Number.isFinite(fault.expiresAt) || fault.expiresAt <= Date.now()) {
      return null;
    }

    if (fault.path !== undefined && typeof fault.path !== "string") {
      return null;
    }

    if (fault.method !== undefined && typeof fault.method !== "string") {
      return null;
    }

    // Support existing latency configurations.
    const type = fault.type ?? "latency";

    if (type === "latency") {
      if (
        !Number.isInteger(fault.delayMs) ||
        fault.delayMs <= 0 ||
        fault.delayMs > MAX_DELAY_MS
      ) {
        return null;
      }

      return { ...fault, type: "latency" };
    }

    if (type === "http_error") {
      if (fault.statusCode !== 500) {
        return null;
      }

      return { ...fault, type: "http_error" };
    }

    return null;
  } catch {
    return null;
  }
}

export async function faultInjection(
  req: IncomingMessage,
  res: ServerResponse,
  next: () => void,
): Promise<void> {
  const path = (req.url || "/").split("?")[0];

  // Never interfere with health checks.
  if (path === "/health" || path === "/ready") {
    next();
    return;
  }

  const fault = await getActiveFault();

  if (!fault) {
    next();
    return;
  }

  if (fault.path && fault.path !== path) {
    next();
    return;
  }

  if (fault.method && fault.method !== req.method) {
    next();
    return;
  }

  if (res.destroyed || res.writableEnded) {
    return;
  }

  // Latency injection
  if (fault.type === "latency") {
    log("warn", "Artificial latency injected", {
      faultType: "latency",
      delayMs: fault.delayMs,
      method: req.method,
      path,
      expiresAt: fault.expiresAt,
    });

    await sleep(fault.delayMs);

    if (!res.destroyed && !res.writableEnded) {
      next();
    }

    return;
  }

  // HTTP error injection
  if (fault.type === "http_error") {
    log("error", "Artificial HTTP error injected", {
      faultType: "http_error",
      statusCode: fault.statusCode,
      method: req.method,
      path,
      expiresAt: fault.expiresAt,
    });

    res.statusCode = fault.statusCode;

    res.setHeader("Content-Type", "application/json");

    res.end(
      JSON.stringify({
        statusCode: fault.statusCode,
        message: "Artificial internal server error",
        error: "Internal Server Error",
      }),
    );

    return;
  }

  next();
}
