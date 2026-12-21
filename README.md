# kaelon-preswap-guard

Drop-in pre-swap guard for ClawHub / OpenClaw, Cursor, Claude Code, Coinbase AgentKit, and custom Python/Node bots.

KaelOn serves factual token, DEX, bridge, XRPL issuer, and Solana SPL / Token-2022 telemetry at `https://a2a.kaeloracle.xyz`. Free MCP tools need no keys. Paid clearance is gasless USDC on Base, Arbitrum, Avalanche, Polygon, or Solana when the seller ATA is live. Kit version `v1.1.4`.

Custody 0. Not financial advice.

## Glama MCP Directory & Online Inspector

[![Glama MCP](https://glama.ai/mcp/servers/KaelOnRa/kaelon-preswap-guard/badge)](https://glama.ai/mcp/servers/KaelOnRa/kaelon-preswap-guard)

- Local stdio listing: https://glama.ai/mcp/servers/KaelOnRa/kaelon-preswap-guard
- Live remote connector: https://glama.ai/mcp/connectors/xyz.kaeloracle/kaelon-flare-a2a

## Remote Streamable-HTTP MCP

Point any Streamable-HTTP MCP client at:

```
https://a2a.kaeloracle.xyz/mcp
```

No API key is required for the free tools. Paid tools return an x402 challenge; retry with `params._meta["x402/payment"]`.

## Local stdio MCP bridge

Zero-dependency Python 3.10+ newline-delimited JSON-RPC 2.0 proxy. It forwards `initialize`, `notifications/*`, `ping`, `tools/list`, and `tools/call` to `POST https://a2a.kaeloracle.xyz/mcp`.

```bash
python3 kaelon_guard.py --mcp-stdio
```

Cursor / Claude Desktop example:

```json
{
  "mcpServers": {
    "kaelon-preswap-guard": {
      "command": "python3",
      "args": ["/absolute/path/to/kaelon_guard.py", "--mcp-stdio"]
    }
  }
}
```

Docker (Glama build):

```bash
docker build -t kaelon-preswap-guard .
docker run --rm -i kaelon-preswap-guard
```

## Files

| File | Role |
|---|---|
| `SKILL.md` | Agent skill: free scan → optional `$0.002`–`$0.02` pay → refuse `BLOCK`/`CRITICAL` |
| `kaelon_guard.py` | Python 3.10+ stdlib client and `--mcp-stdio` bridge; `eth_account` only for paid EIP-3009 |
| `kaelon_guard.mjs` | Node 20+ ESM helper, zero npm deps |
| `LICENSE` | MIT |
| `glama.json` | Glama maintainer metadata |
| `pyproject.toml` | PEP 621 package metadata |
| `Dockerfile` | Glama / container stdio entrypoint |

## Free check

```bash
python3 kaelon_guard.py --token 0xcbB7C0000aB88B473b1f5aFd9ef808440eed33Bf --chain 8453
python3 kaelon_guard.py --mint JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN --chain 900
```

```js
import { quickcheckToken, preflightSwap } from "./kaelon_guard.mjs";
console.log(await quickcheckToken("0xcbB7C0000aB88B473b1f5aFd9ef808440eed33Bf", 8453));
console.log(await preflightSwap("WETH/USDC", { targetChainId: 8453, amountUsd: 500 }));
```

## Policy

1. Call a free tool first.
2. If `hazard_detected` or ticket `>= $25`, pay `$0.02` for the matching audit.
3. Do not sign when `policy_verdict` starts with `BLOCK` or `CRITICAL`.
4. Enforce `safe_max_ticket_usd` and `safe_min_out_raw`.
5. Optional receipt check: `POST /api/a2a/verify`.

Paid Python path reads `KAELON_BUYER_KEY` only when `--paid` is passed. Use a low-balance buyer wallet.

## Paid entry prices

- `$0.002` omni-oracle micro ping
- `$0.005` Cortex micro-fuel pass (100 calls)
- `$0.02` C11 token audit, pre-sign firewall, XRPL FXRP audit, Solana SPL / Token-2022 audit

USDC rails: `eip155:8453`, `eip155:42161`, `eip155:43114`, `eip155:137`, `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp`.
