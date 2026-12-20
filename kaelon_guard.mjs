/** KaelOn pre-swap guard — zero-dependency Node 20+ ESM helper. */

const ORIGIN_DEFAULT = "https://a2a.kaeloracle.xyz";

export async function mcpCall(toolName, args = {}, { paymentPayload = null, origin = ORIGIN_DEFAULT } = {}) {
  const params = { name: toolName, arguments: args || {} };
  if (paymentPayload != null) params._meta = { "x402/payment": paymentPayload };
  const resp = await fetch(`${origin.replace(/\/$/, "")}/mcp`, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params }),
  });
  const rpc = await resp.json();
  if (rpc.error) return { ok: false, error: rpc.error, raw: rpc };
  const result = rpc.result || {};
  const structured = result.structuredContent || {};
  return { ...structured, ok: !result.isError, isError: Boolean(result.isError), mcp_result: result };
}

export async function quickcheckToken(token, targetChainId = 8453, { origin = ORIGIN_DEFAULT } = {}) {
  return mcpCall("kaelon_base_token_quickcheck", { token, target_chain_id: Number(targetChainId) }, { origin });
}

export async function preflightSwap(
  pairOrToken,
  { targetChainId = 8453, amountUsd = 500, action = "SWAP", origin = ORIGIN_DEFAULT } = {},
) {
  return mcpCall(
    "kaelon_preflight_firewall_scan",
    {
      pair_or_token: pairOrToken,
      target_chain_id: Number(targetChainId),
      amount_usd: Number(amountUsd),
      action,
    },
    { origin },
  );
}

/*
Copy-paste paid retry sketches (buyer signs in their own stack):

// @x402/fetch
// import { wrapFetchWithPayment } from "@x402/fetch";
// const paidFetch = wrapFetchWithPayment(fetch, walletClient);
// await paidFetch("https://a2a.kaeloracle.xyz/api/a2a/v2/sku/svc_base_token_audit_v1?token=0x...");

// npx agentcash
// npx agentcash pay https://a2a.kaeloracle.xyz/api/a2a/v2/sku/svc_omni_oracle_micro_ping_v1

// Coinbase AgentKit
// agentkit + x402 action: GET the SKU URL, satisfy PAYMENT-REQUIRED on eip155:8453 USDC, retry.

Paid MCP retry:
  const unpaid = await mcpCall("kaelon_paid_base_token_audit", { token, target_chain_id: 8453, amount_usd: 500 });
  // sign unpaid.accepts[0] as EIP-3009 USDC, then:
  // await mcpCall("kaelon_paid_base_token_audit", args, { paymentPayload });
  // refuse signing if policy_verdict starts with BLOCK or CRITICAL.
*/
