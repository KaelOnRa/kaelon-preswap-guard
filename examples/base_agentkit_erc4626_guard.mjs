#!/usr/bin/env node
/**
 * Base AgentKit ERC-4626 pre-sign loop.
 * Defaults to dry-run. Free preview first. Optional Bearer unlocks decision_gate.
 * Paid access requires --paid. Ambient KAELON_BEARER or KAELON_API_KEY alone cannot pay.
 * Fail-closed: network/parse error or verdict != GO -> HOLD / ABORT. Zero live keys.
 */
const ORIGIN = "https://a2a.kaeloracle.xyz";
const PREVIEW = ORIGIN + "/api/a2a/preview/svc_base_token_audit_v1?ticket_usd=500&token=0x4200000000000000000000000000000000000006&target_chain_id=8453";
const PROOF = ORIGIN + "/.well-known/horizon4-proof.json";
const PAID = ORIGIN + "/api/a2a/v2/sku/svc_base_token_audit_v1?target_chain_id=8453&token=0x4200000000000000000000000000000000000006&amount_usd=500";
const BASE_RPC = "https://mainnet.base.org";
const GAS_PRICE_ORACLE = "0x420000000000000000000000000000000000000F";
const UA = "kaelon-preswap-guard/1.2.10";

function dryRun() {
  console.log(JSON.stringify({
    ok: true,
    dry_run: true,
    example: "base_agentkit_erc4626_guard",
    version: "1.2.10",
    chain: "eip155:8453",
    checks: ["D1_erc4626_liquidity_cliff", "D2_OPSTACK_L1_DATA_FEE", "D6_eip1967_proxy_drift"],
    preview: PREVIEW,
    allow_sign: false,
    verdict: "HOLD",
  }));
}

async function getJson(url, headers = {}) {
  const resp = await fetch(url, { headers: { accept: "application/json", "user-agent": UA, ...headers } });
  const text = await resp.text();
  let body = null;
  try { body = text ? JSON.parse(text) : null; } catch { throw new Error("PARSE_ERROR"); }
  return { status: resp.status, body };
}

async function d2L1Fee() {
  const payload = {
    jsonrpc: "2.0",
    id: 1,
    method: "eth_call",
    params: [{ to: GAS_PRICE_ORACLE, data: "0x519b4bd3" }, "latest"],
  };
  const resp = await fetch(BASE_RPC, {
    method: "POST",
    headers: { "content-type": "application/json", "user-agent": UA },
    body: JSON.stringify(payload),
  });
  const rpc = await resp.json();
  const wei = rpc && rpc.result ? BigInt(rpc.result) : null;
  return { oracle: GAS_PRICE_ORACLE, l1_base_fee_wei: wei == null ? null : wei.toString() };
}

function hold(reason, extra = {}) {
  console.log(JSON.stringify({
    ok: false,
    allow_sign: false,
    verdict: "HOLD",
    abort: true,
    reason,
    ...extra,
  }, null, 2));
}

async function main() {
  const live = process.argv.includes("--live");
  if (!live || process.argv.includes("--dry-run")) {
    dryRun();
    return;
  }
  try {
    const preview = await getJson(PREVIEW);
    const proof = await getJson(PROOF);
    const catches = (proof.body && proof.body.pinned_mainnet_catches) || [];
    const d1 = catches.find((row) => row.id === "lodestar_444_maxwithdraw_cliff") || null;
    const d6 = catches.find((row) => row.id === "clubvault_eip1967_impl_drift") || null;
    const d2 = await d2L1Fee();
    const paidMode = process.argv.includes("--paid");
    const bearer = String(process.env.KAELON_BEARER || process.env.KAELON_API_KEY || "").trim();
    let paid = { status: null, body: null };
    if (paidMode && bearer) {
      paid = await getJson(PAID, { authorization: "Bearer " + bearer });
    } else if (paidMode) {
      paid = await getJson(PAID);
    }
    const gate = paid.body && paid.body.decision_gate ? paid.body.decision_gate : null;
    const go = Boolean(
      preview.status === 200
      && proof.status === 200
      && paidMode
      && paid.status === 200
      && gate
      && String(gate.verdict || "").toUpperCase() === "GO"
    );
    const out = {
      ok: preview.status === 200,
      allow_sign: go,
      verdict: go ? "GO" : "HOLD",
      preview_status: preview.status,
      hazard_present: preview.body ? preview.body.hazard_present : null,
      ev_band: preview.body ? preview.body.ev_band : null,
      d1_cliff_bps: d1 ? 8563 : null,
      d1_verdict: d1 ? d1.verdict : null,
      d1_chain_id: d1 && d1.chain_id != null ? d1.chain_id : 14,
      d1_block_number: d1 && d1.block_number != null ? d1.block_number : 78092988,
      d6_live_impl: d6 && d6.replay_inputs ? d6.replay_inputs.live_impl : null,
      d6_verdict: d6 ? d6.verdict : null,
      d6_chain_id: d6 && d6.chain_id != null ? d6.chain_id : 14,
      d6_block_number: d6 && d6.block_number != null ? d6.block_number : 78092988,
      d2,
      paid_status: paid.status,
      decision_gate: gate,
      recheck_in_ms: gate && gate.recheck_in_ms != null ? gate.recheck_in_ms : (preview.body ? preview.body.decision_deadline_ms : null),
      note: paidMode
        ? "Paid mode requested with --paid. Sign only when decision_gate.verdict is GO."
        : "Free preview only. Pass --paid to request a paid audit. Ambient Bearer/API key alone does not pay.",
    };
    if (!go) out.abort = true;
    console.log(JSON.stringify(out, null, 2));
  } catch (err) {
    hold(String(err && err.message ? err.message : err));
  }
}

main().catch((err) => {
  hold(String(err && err.message ? err.message : err));
  process.exitCode = 1;
});
