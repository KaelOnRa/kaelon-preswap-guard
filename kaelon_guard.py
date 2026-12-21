#!/usr/bin/env python3
"""KaelOn pre-swap guard — stdlib MCP client with optional EIP-3009 USDC pay.

Python 3.10+. Free tools need only urllib. Paid signing needs optional eth_account.
Never logs or stores private keys.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from typing import Any

ORIGIN_DEFAULT = "https://a2a.kaeloracle.xyz"
UA = "kaelon-preswap-guard/1.1.4"
USDC_RAILS: dict[str, dict[str, Any]] = {
    "eip155:8453": {
        "chain_id": 8453,
        "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
        "name": "USD Coin",
        "version": "2",
        "alias": "base",
    },
    "eip155:42161": {
        "chain_id": 42161,
        "asset": "0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
        "name": "USD Coin",
        "version": "2",
        "alias": "arbitrum",
    },
    "eip155:43114": {
        "chain_id": 43114,
        "asset": "0xB97EF9Ef8734C71904D8002F8b6Bc66Dd9c48a6E",
        "name": "USD Coin",
        "version": "2",
        "alias": "avalanche",
    },
    "eip155:137": {
        "chain_id": 137,
        "asset": "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",
        "name": "USD Coin",
        "version": "2",
        "alias": "polygon",
    },
}
_ALIAS_TO_CAIP = {v["alias"]: k for k, v in USDC_RAILS.items()}
_ALIAS_TO_CAIP.update({k: k for k in USDC_RAILS})

try:
    from eth_account import Account
except ImportError:  # free tools still run
    Account = None  # type: ignore[misc, assignment]


def _rail(network: str) -> dict[str, Any]:
    key = _ALIAS_TO_CAIP.get(str(network).strip()) or _ALIAS_TO_CAIP.get(str(network).strip().lower())
    if not key:
        raise ValueError(f"unsupported USDC network: {network}")
    rail = dict(USDC_RAILS[key])
    rail["caip2"] = key
    return rail


def _http_json(url: str, body: dict[str, Any], timeout: float = 20.0) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": UA},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
    data = json.loads(raw or "{}")
    if not isinstance(data, dict):
        raise RuntimeError("MCP_NON_OBJECT")
    return data


def mcp_call(
    tool_name: str,
    arguments: dict | None = None,
    *,
    payment_payload: dict | str | None = None,
    origin: str = ORIGIN_DEFAULT,
) -> dict:
    """Call a KaelOn MCP tool. Paid tools need payment_payload on retry."""
    params: dict[str, Any] = {"name": tool_name, "arguments": dict(arguments or {})}
    if payment_payload is not None:
        params["_meta"] = {"x402/payment": payment_payload}
    rpc = _http_json(
        origin.rstrip("/") + "/mcp",
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params},
    )
    if rpc.get("error"):
        return {"ok": False, "error": rpc.get("error"), "raw": rpc}
    result = rpc.get("result") if isinstance(rpc.get("result"), dict) else {}
    structured = result.get("structuredContent") if isinstance(result.get("structuredContent"), dict) else {}
    out = dict(structured)
    out["ok"] = not bool(result.get("isError"))
    out["isError"] = bool(result.get("isError"))
    out["mcp_result"] = result
    return out


def quickcheck_token(token: str, target_chain_id: int = 8453, *, origin: str = ORIGIN_DEFAULT) -> dict:
    return mcp_call(
        "kaelon_base_token_quickcheck",
        {"token": token, "target_chain_id": int(target_chain_id)},
        origin=origin,
    )


def quickcheck_solana_token(mint: str, *, amount_usd: float = 500.0, origin: str = ORIGIN_DEFAULT) -> dict:
    return mcp_call(
        "kaelon_solana_token_quickcheck",
        {"mint": mint, "amount_usd": float(amount_usd)},
        origin=origin,
    )


def execution_envelope(paid: dict) -> dict:
    raw = paid.get("execution_envelope") if isinstance(paid, dict) else None
    return raw if isinstance(raw, dict) else {}


def atomic_guard_clearance(paid: dict) -> dict:
    raw = paid.get("atomic_guard_clearance") if isinstance(paid, dict) else None
    return raw if isinstance(raw, dict) else {}


def claim_fdc_swap_rebate(
    *,
    chain_id: int,
    tx_hash: str,
    trader_wallet: str,
    receipt_id: str | None = None,
    fdc_evm_tx_proof_hex: str | None = None,
    origin: str = ORIGIN_DEFAULT,
) -> dict:
    args: dict[str, Any] = {
        "chain_id": int(chain_id),
        "tx_hash": tx_hash,
        "trader_wallet": trader_wallet,
    }
    if receipt_id:
        args["receipt_id"] = receipt_id
    if fdc_evm_tx_proof_hex:
        args["fdc_evm_tx_proof_hex"] = fdc_evm_tx_proof_hex
    return mcp_call("kaelon_verify_fdc_swap_rebate", args, origin=origin)


def preflight_swap(
    pair_or_token: str,
    *,
    target_chain_id: int = 8453,
    amount_usd: float = 500.0,
    action: str = "SWAP",
    origin: str = ORIGIN_DEFAULT,
) -> dict:
    return mcp_call(
        "kaelon_preflight_firewall_scan",
        {
            "pair_or_token": pair_or_token,
            "target_chain_id": int(target_chain_id),
            "amount_usd": float(amount_usd),
            "action": str(action),
        },
        origin=origin,
    )


def _pick_accept(challenge: dict[str, Any], pay_network: str) -> dict[str, Any]:
    rail = _rail(pay_network)
    accepts = challenge.get("accepts") if isinstance(challenge.get("accepts"), list) else []
    if not accepts and isinstance(challenge.get("payment_required"), dict):
        accepts = challenge["payment_required"].get("accepts") or []
    for row in accepts:
        if not isinstance(row, dict):
            continue
        net = str(row.get("network") or "")
        if net in {rail["caip2"], rail["alias"], rail["alias"].upper()}:
            return dict(row)
    raise ValueError(f"no accept for {rail['caip2']}")


def sign_eip3009_usdc_payment(challenge_accept: dict, private_key_hex: str) -> dict:
    """Sign a gasless USDC TransferWithAuthorization for one of the 4 EVM rails."""
    if Account is None:
        raise RuntimeError("eth_account is required for paid EIP-3009 signing")
    if not isinstance(challenge_accept, dict):
        raise ValueError("challenge_accept must be an object")
    rail = _rail(str(challenge_accept.get("network") or "eip155:8453"))
    extra = challenge_accept.get("extra") if isinstance(challenge_accept.get("extra"), dict) else {}
    name = str(extra.get("name") or rail["name"])
    version = str(extra.get("version") or rail["version"])
    asset = str(challenge_accept.get("asset") or rail["asset"])
    pay_to = str(challenge_accept.get("payTo") or "")
    amount = int(challenge_accept.get("amount") or challenge_accept.get("maxAmountRequired") or 0)
    if amount <= 0 or not pay_to:
        raise ValueError("challenge_accept missing amount/payTo")
    acct = Account.from_key(private_key_hex)
    now = int(time.time())
    nonce = secrets.token_bytes(32)
    typed = {
        "types": {
            "EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"},
            ],
            "TransferWithAuthorization": [
                {"name": "from", "type": "address"},
                {"name": "to", "type": "address"},
                {"name": "value", "type": "uint256"},
                {"name": "validAfter", "type": "uint256"},
                {"name": "validBefore", "type": "uint256"},
                {"name": "nonce", "type": "bytes32"},
            ],
        },
        "primaryType": "TransferWithAuthorization",
        "domain": {
            "name": name,
            "version": version,
            "chainId": int(rail["chain_id"]),
            "verifyingContract": asset,
        },
        "message": {
            "from": acct.address,
            "to": pay_to,
            "value": amount,
            "validAfter": 0,
            "validBefore": now + 300,
            "nonce": nonce,
        },
    }
    signed = Account.sign_typed_data(acct.key, full_message=typed)
    sig = signed.signature.hex()
    if not sig.startswith("0x"):
        sig = "0x" + sig
    accepted = dict(challenge_accept)
    accepted["network"] = rail["caip2"]
    accepted["amount"] = str(amount)
    accepted["asset"] = asset
    accepted["payTo"] = pay_to
    return {
        "x402Version": 2,
        "accepted": accepted,
        "payload": {
            "signature": sig,
            "authorization": {
                "from": acct.address,
                "to": pay_to,
                "value": str(amount),
                "validAfter": "0",
                "validBefore": str(now + 300),
                "nonce": "0x" + nonce.hex(),
            },
        },
    }


def _verdict_blocks(verdict: Any) -> bool:
    text = str(verdict or "").upper()
    return text.startswith("BLOCK") or text.startswith("CRITICAL")


def guard_token_before_swap(
    token: str,
    *,
    target_chain_id: int = 8453,
    amount_usd: float = 500.0,
    buyer_private_key: str | None = None,
    pay_network: str = "eip155:8453",
    auto_pay_above_usd: float = 25.0,
    origin: str = ORIGIN_DEFAULT,
) -> dict:
    """Free quickcheck, optional $0.02 paid C11 audit, then allow/deny."""
    free = quickcheck_token(token, target_chain_id, origin=origin)
    hazard = bool(free.get("hazard_detected"))
    need_paid = bool(buyer_private_key) and (hazard or float(amount_usd) >= float(auto_pay_above_usd))
    if not need_paid:
        verdict = free.get("policy_verdict") or free.get("risk_band") or ("HAZARD" if hazard else "CLEAR")
        allow = (not hazard) and (not _verdict_blocks(verdict))
        return {
            "allow_swap": bool(allow),
            "mode": "free_quickcheck",
            "verdict": verdict,
            "safe_max_ticket_usd": free.get("safe_max_ticket_usd"),
            "receipt_id": None,
            "raw": free,
        }

    args = {
        "token": token,
        "target_chain_id": int(target_chain_id),
        "amount_usd": float(amount_usd),
    }
    unpaid = mcp_call("kaelon_paid_base_token_audit", args, origin=origin)
    accept = _pick_accept(unpaid, pay_network)
    payment = sign_eip3009_usdc_payment(accept, str(buyer_private_key))
    paid = mcp_call("kaelon_paid_base_token_audit", args, payment_payload=payment, origin=origin)
    verdict = paid.get("policy_verdict") or paid.get("risk_band")
    ticket = paid.get("safe_max_ticket_usd")
    allow = bool(paid.get("ok")) and (not _verdict_blocks(verdict))
    if ticket is not None:
        try:
            allow = allow and float(amount_usd) <= float(ticket)
        except (TypeError, ValueError):
            pass
    receipt = None
    meta = ((paid.get("mcp_result") or {}).get("_meta") or {}) if isinstance(paid.get("mcp_result"), dict) else {}
    pay_resp = meta.get("x402/payment-response") if isinstance(meta, dict) else None
    if isinstance(pay_resp, dict):
        receipt = pay_resp.get("receiptId") or pay_resp.get("receipt_id")
    receipt = receipt or paid.get("receipt_id")
    return {
        "allow_swap": bool(allow),
        "mode": "paid_c11",
        "verdict": verdict,
        "safe_max_ticket_usd": ticket,
        "receipt_id": receipt,
        "raw": paid,
    }


def _rpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": int(code), "message": str(message)}}


def _mcp_should_reply(msg: dict[str, Any]) -> bool:
    method = str(msg.get("method") or "")
    if method.startswith("notifications/"):
        return False
    return "id" in msg


def run_mcp_stdio(origin: str = ORIGIN_DEFAULT, *, stdin: Any = None, stdout: Any = None) -> int:
    """Newline-delimited JSON-RPC 2.0 stdio proxy to POST {origin}/mcp.

    Forwards initialize, notifications/*, ping, tools/list, and tools/call.
    Writes nothing to stdout for JSON-RPC notifications that have no id.
    """
    inn = sys.stdin if stdin is None else stdin
    out = sys.stdout if stdout is None else stdout
    url = origin.rstrip("/") + "/mcp"
    for raw_line in inn:
        line = raw_line.strip() if isinstance(raw_line, str) else str(raw_line).strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            out.write(json.dumps(_rpc_error(None, -32700, "Parse error")) + "\n")
            out.flush()
            continue
        if not isinstance(msg, dict):
            out.write(json.dumps(_rpc_error(None, -32600, "Invalid Request")) + "\n")
            out.flush()
            continue
        reply = _mcp_should_reply(msg)
        req_id = msg.get("id") if reply else None
        try:
            rpc = _http_json(url, msg)
        except Exception as exc:  # noqa: BLE001 — keep the stdio loop alive
            if reply:
                out.write(json.dumps(_rpc_error(req_id, -32000, f"transport failure: {exc}")) + "\n")
                out.flush()
            continue
        if not reply:
            continue
        if not isinstance(rpc, dict) or ("result" not in rpc and "error" not in rpc):
            out.write(json.dumps(_rpc_error(req_id, -32000, "invalid upstream MCP response")) + "\n")
            out.flush()
            continue
        rpc.setdefault("jsonrpc", "2.0")
        rpc.setdefault("id", req_id)
        out.write(json.dumps(rpc, separators=(",", ":")) + "\n")
        out.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only KaelOn pre-swap token guard")
    ap.add_argument("--token")
    ap.add_argument("--mint")
    ap.add_argument("--chain", type=int, default=8453)
    ap.add_argument("--amount-usd", type=float, default=500.0)
    ap.add_argument("--origin", default=ORIGIN_DEFAULT)
    ap.add_argument("--paid", action="store_true", help="optional paid C11 audit; reads KAELON_BUYER_KEY")
    ap.add_argument("--pay-network", default="eip155:8453")
    ap.add_argument("--mcp-stdio", action="store_true", help="JSON-RPC 2.0 stdio MCP proxy to the remote origin")
    args = ap.parse_args(argv)
    if args.mcp_stdio:
        return run_mcp_stdio(origin=args.origin)
    key = os.environ.get("KAELON_BUYER_KEY") if args.paid else None
    if args.paid and not key:
        print("STOP: --paid requires KAELON_BUYER_KEY in the environment", file=sys.stderr)
        return 2
    if args.mint or int(args.chain) == 900:
        mint = str(args.mint or args.token or "").strip()
        if not mint:
            print("STOP: --mint is required for Solana", file=sys.stderr)
            return 2
        out = {
            "allow_swap": True,
            "mode": "free_solana_quickcheck",
            "verdict": None,
            "safe_max_ticket_usd": None,
            "receipt_id": None,
            "raw": quickcheck_solana_token(mint, amount_usd=args.amount_usd, origin=args.origin),
        }
        raw = out["raw"] if isinstance(out["raw"], dict) else {}
        verdict = raw.get("risk_band") or raw.get("policy_verdict")
        out["verdict"] = verdict
        out["allow_swap"] = (not bool(raw.get("hazard_detected"))) and (not _verdict_blocks(verdict))
    else:
        if not args.token:
            print("STOP: --token is required", file=sys.stderr)
            return 2
        out = guard_token_before_swap(
            args.token,
            target_chain_id=args.chain,
            amount_usd=args.amount_usd,
            buyer_private_key=key,
            pay_network=args.pay_network,
            origin=args.origin,
        )
    safe = {k: out[k] for k in ("allow_swap", "mode", "verdict", "safe_max_ticket_usd", "receipt_id")}
    raw = out.get("raw") if isinstance(out.get("raw"), dict) else {}
    safe["hazard_detected"] = raw.get("hazard_detected")
    safe["risk_band"] = raw.get("risk_band")
    safe["chain_id"] = raw.get("chain_id") or args.chain
    print(json.dumps(safe, indent=2))
    return 0 if out.get("mode") else 1


if __name__ == "__main__":
    raise SystemExit(main())
