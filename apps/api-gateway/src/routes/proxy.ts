import type { FastifyInstance, FastifyPluginAsync } from "fastify";

import { extractAgentSignal } from "../proxy/signals.js";

/**
 * Routes mounted at ``/proxy/agent/*``. Phase 1 is a scaffold: it surfaces
 * the AI signal extraction so we can smoke-test the layout, but does not
 * yet verify HMAC or forward to the backend. Phase 2 fills in:
 *   - ``verifyAppProxyHmac()`` against the App Proxy shared secret,
 *   - ``fetch(`${app.backendUrl}/commerce/v1/offer`, ...)`` for live data.
 */
export const registerProxyRoutes: FastifyPluginAsync = async (
  app: FastifyInstance,
) => {
  app.get("/health", async () => ({ status: "ok", scope: "proxy" }));

  app.get("/offer", async (req, reply) => {
    const query = req.query as Record<string, string | undefined>;
    const signal = extractAgentSignal({
      query,
      userAgent: req.headers["user-agent"],
      forwardedFor: req.headers["x-forwarded-for"] as string | undefined,
    });

    return reply.code(501).send({
      error: "not_implemented",
      message:
        "Phase 2 wires HMAC verify + forward to backend /commerce/v1/offer.",
      signal,
    });
  });
};
