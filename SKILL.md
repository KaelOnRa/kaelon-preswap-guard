---
name: kaelon-preswap-guard
description: Pre-swap C11 and Solana token audit, DEX slippage firewall, and XRPL issuer check via KaelOn MCP and gasless x402 USDC.
---

# KaelOn pre-swap guard

Use this skill **before** an autonomous trading or DeFi agent signs a swap, bridge, or XRPL IOU payment.

Origin: `https://a2a.kaeloracle.xyz`  
MCP: `POST https://a2a.kaeloracle.xyz/mcp` (Streamable HTTP, JSON-RPC 2.0)  
Local stdio bridge: `python3 kaelon_guard.py --mcp-stdio`  
Custody: `0`. No KaelOn keys. Buyer keys stay in the caller wallet.

Factual telemetry only. Not financial advice.

## Decision workflow

### Step 1 — Free flypaper (`0` keys, warm `<50ms`)

Call one free tool:

| Intent | MCP tool | Typical arguments |
|---|---|---|
| ERC-20 bytecode on Base / Arb / OP / Avax / XDC / Flare | `kaelon_base_token_quickcheck` | `{token, target_chain_id}` |
| Solana SPL / Token-2022 mint | `kaelon_solana_token_quickcheck` | `{mint, amount_usd}` |
| DEX swap or Fely corridor | `kaelon_preflight_firewall_scan` | `{pair_or_token, target_chain_id, amount_usd, action}` |
| XRPL RLUSD / IOU issuer | `kaelon_xrpl_fxrp_quickcheck` | `{issuer, currency, amount_usd}` |
| Guarded-swap fuel rebate | `kaelon_verify_fdc_swap_rebate` | `{chain_id, tx_hash, trader_wallet}` |

Read `hazard_detected`, `risk_band`, and any teaser fields. Free tools withhold full selectors, pool depth, Token-2022 extension details, and Ed25519 clearance.

### Step 2 — Auto-approve `$0.002`–`$0.02` gasless USDC

Pay when `hazard_detected == true` **or** `amount_usd >= 25`.

Accepted gasless USDC rails (EIP-3009, buyer pays no native gas):

- `eip155:8453` Base
- `eip155:42161` Arbitrum
- `eip155:43114` Avalanche
- `eip155:137` Polygon
- `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp` Solana USDC when the seller ATA is live

Paid upgrades:

| Need | MCP tool | Price |
|---|---|---|
| Full C11 token audit | `kaelon_paid_base_token_audit` | `$0.02` |
| Pre-sign DEX / bridge firewall | `kaelon_paid_presign_firewall` | `$0.02` |
| Solana SPL / Token-2022 audit | `kaelon_paid_solana_token_audit` | `$0.02` |
| XRPL FXRP basis audit | `kaelon_paid_xrpl_fxrp_audit` | `$0.02` |
| Compact 10-asset snapshot | HTTP `svc_omni_oracle_micro_ping_v1` | `$0.002` |
| 100 stateless Cortex calls | HTTP `svc_cortex_micro_fuel_pass_v1` | `$0.005` (`$0.00005`/call) |

Paid deliverables may include `execution_envelope` and `atomic_guard_clearance`. Those are ready-to-sign templates. The caller still signs in its own wallet.

x402 v2 retry: unpaid paid-tool calls return `isError: true` + `PaymentRequired`. Sign EIP-3009, then retry with `params._meta["x402/payment"] = <PaymentPayload>`.

Cap auto-pay. Use a low-balance buyer wallet. Never a treasury or vault key.

### Step 3 — Enforce the paid verdict

Refuse transaction signing whenever `policy_verdict` starts with `BLOCK` or `CRITICAL`.

Also enforce:

- `safe_max_ticket_usd` as the largest ticket the audit allows
- `safe_min_out_raw` as the on-chain minimum-out floor

Optionally verify the Ed25519 receipt: `POST https://a2a.kaeloracle.xyz/api/a2a/verify`.

After a guarded swap, call `claim_fdc_swap_rebate(...)` to mint `+25` Cortex fuel credits. Disk quota stays unchanged.

## Drop-in helpers

```bash
python3 kaelon_guard.py --token 0xcbB7C0000aB88B473b1f5aFd9ef808440eed33Bf --chain 8453
python3 kaelon_guard.py --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --chain 900
python3 kaelon_guard.py --mcp-stdio
```

Python (`kaelon_guard.py`) and Node 20 ESM (`kaelon_guard.mjs`) wrap the free MCP tools. Paid signing is optional and only runs when the caller supplies a buyer key.
