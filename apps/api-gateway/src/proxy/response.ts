import type { FastifyReply } from "fastify";

/**
 * Fail-open helper: return an empty ``application/liquid`` fragment so the
 * Shopify storefront continues rendering normally even when our gateway
 * cannot serve the agent. Status code 200 is intentional -- a 5xx would
 * cause Shopify to surface a Liquid error to the merchant's customer.
 */
export function failOpenLiquid(reply: FastifyReply): FastifyReply {
  return reply.code(200).type("application/liquid").send("");
}

export function jsonResponse<T>(reply: FastifyReply, body: T): FastifyReply {
  return reply.code(200).type("application/json").send(body);
}
