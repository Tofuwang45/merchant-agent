/**
 * AI traffic signal extraction.
 *
 * Combines an explicit ``?src=`` query parameter (highest precedence) with
 * a conservative User-Agent regex to map a request onto the canonical
 * ``AgentSource`` enum mirrored from the Python backend. Phase 2 wires
 * this into the proxy route and forwards the result downstream.
 */

export type AgentSource =
  | "gpt"
  | "perplexity"
  | "claude"
  | "gemini"
  | "copilot"
  | "generic_ai"
  | "human";

const AI_UA_REGEX =
  /(GPTBot|ChatGPT-User|PerplexityBot|ClaudeBot|Google-Extended|Applebot-Extended|Bytespider|CCBot)/i;

const SRC_MAP: Record<string, AgentSource> = {
  gpt: "gpt",
  chatgpt: "gpt",
  perplexity: "perplexity",
  claude: "claude",
  gemini: "gemini",
  copilot: "copilot",
};

export interface SignalInput {
  query: Record<string, string | undefined>;
  userAgent: string | undefined;
  forwardedFor: string | undefined;
}

export interface SignalResult {
  source: AgentSource;
  clientIp: string | undefined;
}

export function extractAgentSignal(input: SignalInput): SignalResult {
  const explicit = input.query.src?.toLowerCase();
  if (explicit && SRC_MAP[explicit] !== undefined) {
    return {
      source: SRC_MAP[explicit] as AgentSource,
      clientIp: firstHop(input.forwardedFor),
    };
  }

  const ua = input.userAgent ?? "";
  const match = ua.match(AI_UA_REGEX);
  if (match) {
    const token = match[1]?.toLowerCase() ?? "";
    if (token.includes("gpt") || token.includes("chatgpt")) {
      return { source: "gpt", clientIp: firstHop(input.forwardedFor) };
    }
    if (token.includes("perplexity")) {
      return { source: "perplexity", clientIp: firstHop(input.forwardedFor) };
    }
    if (token.includes("claude")) {
      return { source: "claude", clientIp: firstHop(input.forwardedFor) };
    }
    return { source: "generic_ai", clientIp: firstHop(input.forwardedFor) };
  }

  return { source: "human", clientIp: firstHop(input.forwardedFor) };
}

function firstHop(value: string | undefined): string | undefined {
  if (!value) return undefined;
  const first = value.split(",")[0];
  return first?.trim();
}
