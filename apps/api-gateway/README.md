# @merchant-agent/api-gateway

Node Fastify gateway in front of the Python `merchant_agent` backend.

## Phase status

- **Phase 1 (this scaffold):** routes mount, AI signal extraction works,
  fail-open hook returns an empty `application/liquid` fragment.
- **Phase 2 (next):** real Shopify App Proxy HMAC verification, forwarding
  to `${backendUrl}/commerce/v1/offer`, Storefront/Admin GraphQL clients.

## Scripts

```bash
pnpm --filter @merchant-agent/api-gateway test       # vitest
pnpm --filter @merchant-agent/api-gateway typecheck  # tsc --noEmit
pnpm --filter @merchant-agent/api-gateway dev        # tsx watch src/index.ts
```

## Layout

```
src/
  index.ts            -- listen()
  server.ts           -- Fastify factory + fail-open error hook
  proxy/
    hmac.ts           -- (stub) Shopify App Proxy HMAC verify
    signals.ts        -- ?src= + UA regex -> AgentSource
    response.ts       -- json vs application/liquid helpers
  routes/
    proxy.ts          -- /proxy/agent/* (Phase 2 forwards to backend)
  mocks/
    proxy-mock.ts     -- (stub) signProxyRequest() helper
test/
  smoke.test.ts
```
