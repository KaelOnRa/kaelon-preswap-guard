#!/usr/bin/env python3
"""Solana Jupiter SPL / Token-2022 pre-swap check. Stdlib only. Fail-closed."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

ORIGIN = "https://a2a.kaeloracle.xyz"
UA = "kaelon-preswap-guard/1.2.8"
JUP_MINT = "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"
PREVIEW = ORIGIN + "/api/a2a/preview/svc_solana_token_audit_v1?ticket_usd=500&mint=" + JUP_MINT
PAID = ORIGIN + "/api/a2a/v2/sku/svc_solana_token_audit_v1?mint=" + JUP_MINT + "&amount_usd=500"
MCP = ORIGIN + "/mcp"


def _req(url: str, data: bytes | None = None, headers: dict | None = None) -> tuple[int, dict]:
    hdrs = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            body = {"raw": raw.decode("utf-8", "replace")}
        return exc.code, body


def dry_run() -> None:
    print(json.dumps({
        "ok": True,
        "dry_run": True,
        "example": "solana_jupiter_token2022_guard",
        "version": "1.2.8",
        "mint": JUP_MINT,
        "checks": ["PermanentDelegate", "transfer_fee_hook"],
        "preview": PREVIEW,
    }))


def main() -> int:
    if "--dry-run" in sys.argv:
        dry_run()
        return 0
    preview_status, preview = _req(PREVIEW)
    mcp_body = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "kaelon_solana_token_quickcheck", "arguments": {"mint": JUP_MINT, "amount_usd": 500}},
    }).encode("utf-8")
    mcp_status, mcp = _req(MCP, data=mcp_body, headers={"Content-Type": "application/json"})
    structured = ((mcp.get("result") or {}).get("structuredContent") or {}) if isinstance(mcp, dict) else {}
    paid_mode = "--paid" in sys.argv
    bearer = (os.environ.get("KAELON_BEARER") or os.environ.get("KAELON_API_KEY") or "").strip()
    paid_status, paid, gate = None, {}, None
    if paid_mode:
        paid_headers = {"Authorization": "Bearer " + bearer} if bearer else None
        paid_status, paid = _req(PAID, headers=paid_headers)
        gate = paid.get("decision_gate") if isinstance(paid, dict) else None
    result = mcp.get("result") if isinstance(mcp, dict) else None
    verdict = str(structured.get("policy_verdict") or structured.get("risk_band") or "").upper()
    allow = (
        preview_status == 200
        and mcp_status == 200
        and isinstance(mcp, dict)
        and "error" not in mcp
        and isinstance(result, dict)
        and result.get("isError") is not True
        and structured.get("ok") is True
        and structured.get("isError") is False
        and structured.get("hazard_detected") is False
        and verdict in {"CLEAR", "LOW", "PASS", "PARITY_CLEAN"}
    )
    if paid_mode and not (isinstance(gate, dict) and str(gate.get("verdict") or "").upper() == "GO"):
        allow = False
    print(json.dumps({
        "ok": preview_status == 200 and mcp_status == 200,
        "allow_sign": allow,
        "mint": JUP_MINT,
        "preview_status": preview_status,
        "hazard_present": preview.get("hazard_present"),
        "ev_band": preview.get("ev_band"),
        "quickcheck_verdict": verdict or None,
        "paid_status": paid_status,
        "decision_gate": gate,
        "recheck_in_ms": (gate or {}).get("recheck_in_ms") if isinstance(gate, dict) else preview.get("decision_deadline_ms"),
        "note": "Refuse Jupiter signing unless allow_sign is true. Paid audit runs only with --paid.",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
