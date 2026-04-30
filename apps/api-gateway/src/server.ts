import Fastify, { type FastifyInstance } from "fastify";

import { registerProxyRoutes } from "./routes/proxy.js";
import { failOpenLiquid } from "./proxy/response.js";

export interface ServerOptions {
  /**
   * Base URL of the Python commerce backend. Phase 2 replaces this with a
   * real call to `${backendUrl}/commerce/v1/offer`.
   */
  backendUrl?: string;
  logger?: boolean;
}

export async function buildServer(
  opts: ServerOptions = {},
): Promise<FastifyInstance> {
  const app = Fastify({ logger: opts.logger ?? false });

  app.decorate("backendUrl", opts.backendUrl ?? "http://127.0.0.1:8000");

  // Fail-open hook: any thrown handler error becomes an empty
  // ``application/liquid`` fragment so the merchant storefront keeps
  // rendering instead of surfacing a 5xx to the customer. Phase 2 may
  // upgrade this to a 302 redirect to the origin product page.
  app.setErrorHandler((err: Error, _req, reply) => {
    app.log?.warn?.({ err: err.message }, "fail_open_handler");
    return failOpenLiquid(reply);
  });

  app.get("/health", async () => ({ status: "ok" }));

  await app.register(registerProxyRoutes, { prefix: "/proxy/agent" });

  return app;
}

declare module "fastify" {
  interface FastifyInstance {
    backendUrl: string;
  }
}
