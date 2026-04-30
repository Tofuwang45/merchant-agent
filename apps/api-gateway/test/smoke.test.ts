import { describe, expect, it } from "vitest";

import { extractAgentSignal } from "../src/proxy/signals.js";
import { buildServer } from "../src/server.js";

describe("api-gateway smoke", () => {
  it("starts and responds on /health", async () => {
    const app = await buildServer();
    try {
      const res = await app.inject({ method: "GET", url: "/health" });
      expect(res.statusCode).toBe(200);
      expect(res.json()).toEqual({ status: "ok" });
    } finally {
      await app.close();
    }
  });

  it("mounts /proxy/agent/* and surfaces extracted AI signal", async () => {
    const app = await buildServer();
    try {
      const res = await app.inject({
        method: "GET",
        url: "/proxy/agent/offer?src=gpt",
        headers: { "user-agent": "Mozilla/5.0" },
      });
      expect(res.statusCode).toBe(501);
      const body = res.json() as { signal: { source: string } };
      expect(body.signal.source).toBe("gpt");
    } finally {
      await app.close();
    }
  });
});

describe("extractAgentSignal", () => {
  it("prefers ?src= over UA", () => {
    expect(
      extractAgentSignal({
        query: { src: "perplexity" },
        userAgent: "Mozilla/5.0 (compatible; GPTBot/1.0)",
        forwardedFor: undefined,
      }).source,
    ).toBe("perplexity");
  });

  it("falls back to UA regex", () => {
    expect(
      extractAgentSignal({
        query: {},
        userAgent: "Mozilla/5.0 (compatible; ClaudeBot/1.0)",
        forwardedFor: "1.2.3.4, 5.6.7.8",
      }),
    ).toEqual({ source: "claude", clientIp: "1.2.3.4" });
  });

  it("defaults to human", () => {
    expect(
      extractAgentSignal({
        query: {},
        userAgent: "Mozilla/5.0",
        forwardedFor: undefined,
      }).source,
    ).toBe("human");
  });
});
