/**
 * Shopify App Proxy HMAC verification.
 *
 * Phase 2 will implement the real algorithm:
 *   1. sort all query params alphabetically except ``signature``,
 *   2. concatenate as ``key=value`` (no ``&`` between pairs),
 *   3. HMAC-SHA256 with the App Proxy shared secret, hex-encode,
 *   4. compare against ``signature`` via ``crypto.timingSafeEqual``,
 *   5. reject if ``timestamp`` is older than 60 seconds (replay window).
 *
 * This stub returns a deterministic ``unverified`` so the route layer
 * compiles and Phase 2 has a one-line drop-in target.
 */

export interface HmacVerifyInput {
  query: Record<string, string>;
  secret: string;
  now?: number;
}

export type HmacVerifyResult =
  | { ok: true; shop: string }
  | { ok: false; reason: "missing_signature" | "bad_signature" | "expired" | "stub" };

export function verifyAppProxyHmac(_input: HmacVerifyInput): HmacVerifyResult {
  // TODO(phase-2): real HMAC verification.
  return { ok: false, reason: "stub" };
}
