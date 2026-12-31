# KaelOn HORIZON-4 Pre-Sign Guard

Wire KaelOn into an EVM, Solana, or Flare execution bot in 3 lines. Custody 0. Factual telemetry only.

Origin: https://a2a.kaeloracle.xyz
Remote MCP: https://a2a.kaeloracle.xyz/mcp

## 3 doors

1. $0.002 Pipe Proof: `svc_omni_oracle_micro_ping_v1`
2. $0.02-$0.03 HORIZON-4 Pre-Sign Guard: `svc_base_token_audit_v1`, `svc_solana_token_audit_v1`, `svc_chain14_presign_firewall_v1`, `svc_rwa_commodity_token_audit_v1`
3. $1.00 = 1,000 credit pass: set `KAELON_BEARER` from https://a2a.kaeloracle.xyz/pass

## 3-line wire

```bash
npx -y github:KaelOnRa/kaelon-preswap-guard --mcp
pip install git+https://github.com/KaelOnRa/kaelon-preswap-guard.git
# or point a Streamable-HTTP MCP client at https://a2a.kaeloracle.xyz/mcp
```

Optional Bearer: `KAELON_BEARER` or `KAELON_API_KEY`. Optional x402 signer: `KAELON_BUYER_KEY`. Private keys stay local.

Free preview first: `GET https://a2a.kaeloracle.xyz/api/a2a/preview/{sku_id}?ticket_usd=500`

Do not sign unless the guard returns an allow verdict. See `examples/` for Base AgentKit, Solana Jupiter, and Flare Fely solver templates.
