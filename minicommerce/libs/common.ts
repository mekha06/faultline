import "reflect-metadata";
import {
  Controller,
  Get,
  Module,
  HttpException,
  BadRequestException,
  Type,
} from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import { Pool } from "pg";
import { requestLogger } from "./request-logger";
import { faultInjection } from "./fault-injection";

export const db = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 5,
  connectionTimeoutMillis: 2000,
  statement_timeout: 4000,
});

@Controller()
class Health {
  @Get("health")
  health() {
    return {
      status: "ok",
      service: process.env.SERVICE,
    };
  }

  @Get("ready")
  async ready() {
    if (process.env.DATABASE_URL) {
      await db.query("SELECT 1");
    }

    return { status: "ready" };
  }
}

export async function start(controller: Type<any>) {
  @Module({ controllers: [Health, controller] })
  class App {}

  const app = await NestFactory.create(App);

  // Register structured request logging middleware
  app.use(requestLogger);

  // Register controlled fault injection middleware
  app.use(faultInjection);

  app.enableShutdownHooks();

  await app.listen(3000, "0.0.0.0");
}

export function positive(v: unknown) {
  if (
    typeof v !== "number" ||
    !Number.isSafeInteger(v) ||
    v < 1 ||
    v > 1000000
  ) {
    throw new BadRequestException("Expected positive integer <= 1000000");
  }

  return v;
}

export async function call(service: string, path: string, body?: unknown) {
  let res: Response;

  try {
    res = await fetch(`http://${service}:3000${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: {
        "content-type": "application/json",
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(5000),
    });
  } catch {
    throw new HttpException(`${service} unavailable`, 503);
  }

  const data = await res.json();

  if (!res.ok) {
    throw new HttpException(data, res.status);
  }

  return data;
}
