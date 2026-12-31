# KaelOn HORIZON-4 Pre-Sign Guard

Wire KaelOn into an EVM, Solana, or Flare execution bot. Custody 0. Factual telemetry only.

Origin: https://a2a.kaeloracle.xyz
Remote MCP: https://a2a.kaeloracle.xyz/mcp

Preferred path: point a Streamable-HTTP MCP client at the remote URL. No local install is required.

## 3 doors

1. $0.002 Pipe Proof: `svc_omni_oracle_micro_ping_v1`
2. $0.02-$0.03 HORIZON-4 Pre-Sign Guard: `svc_base_token_audit_v1`, `svc_solana_token_audit_v1`, `svc_chain14_presign_firewall_v1`, `svc_rwa_commodity_token_audit_v1`
3. $1.00 = 1,000 credit pass: set `KAELON_BEARER` from https://a2a.kaeloracle.xyz/pass

## Optional local stdio bridge

These commands download and execute third-party code with the caller permissions and can change the local Node or Python environment. Review the pinned revision first. Run without production wallet keys. Ask the operator before executing.

```bash
npx -y github:KaelOnRa/kaelon-preswap-guard#v1.2.10 --mcp
pip install "git+https://github.com/KaelOnRa/kaelon-preswap-guard.git@v1.2.10"
```

Use the `v1.2.10` tag only. Do not install from a mutable branch ref.

Optional Bearer: `KAELON_BEARER` or `KAELON_API_KEY`. Optional x402 signer: `KAELON_BUYER_KEY`. Private keys stay local. The Node `--mcp` bridge attaches Bearer only on `kaelon_paid_*` tools/call and reserves local spend caps first.

Free preview first: `GET https://a2a.kaeloracle.xyz/api/a2a/preview/{sku_id}?ticket_usd=500`

Do not sign unless the guard returns an allow verdict. See `examples/` for Base AgentKit, Solana Jupiter, and Flare Fely solver templates. Those templates default to dry-run and HOLD unless `--live` is passed and the decision gate is GO.
