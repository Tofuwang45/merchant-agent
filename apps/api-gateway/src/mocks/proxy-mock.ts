/**
 * Test helper that will produce fully-signed Shopify App Proxy query
 * strings once Phase 2 lands real HMAC verification. Phase 1 ships only
 * the type surface so future tests can import a stable signature.
 */

export interface SignProxyRequestInput {
  shop: string;
  path: string;
  query: Record<string, string>;
  secret: string;
  timestamp?: number;
}

export interface SignedProxyRequest {
  url: string;
  query: Record<string, string>;
}

export function signProxyRequest(
  _input: SignProxyRequestInput,
): SignedProxyRequest {
  // TODO(phase-2): build the alphabetically-sorted ``key=value`` blob,
  // HMAC-SHA256 with ``secret``, and append ``signature=<hex>``.
  throw new Error("signProxyRequest is a Phase 2 stub");
}
