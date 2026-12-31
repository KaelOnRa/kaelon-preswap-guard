#!/usr/bin/env python3
"""Chain-14 Fely ERC-7683 USDC -> FXRP/USDT0 solver pre-fill guard. Stdlib only. Default dry-run."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

ORIGIN = "https://a2a.kaeloracle.xyz"
UA = "kaelon-preswap-guard/1.2.10"
PREVIEW = (
    ORIGIN
    + "/api/a2a/preview/svc_chain14_presign_firewall_v1"
    + "?ticket_usd=500&pair=FXRP/USDT0&action=SWAP&amount_usd=25"
)
PAID = ORIGIN + "/api/a2a/v2/sku/svc_chain14_presign_firewall_v1?pair=FXRP/USDT0&action=SWAP&amount_usd=25"
PROOF = ORIGIN + "/.well-known/horizon4-proof.json"


def _req(url: str, headers: dict | None = None) -> tuple[int, dict]:
    hdrs = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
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
        "example": "flare_fely_solver_guard",
        "version": "1.2.10",
        "chain": "eip155:14",
        "intent": "Fely ERC-7683 USDC -> FXRP/USDT0",
        "checks": ["chain14_presign_firewall", "Helicon_SAE_0.0_bps"],
        "preview": PREVIEW,
        "allow_fill": False,
        "verdict": "HOLD",
    }))


def hold(reason: str) -> int:
    print(json.dumps({
        "ok": False,
        "allow_fill": False,
        "verdict": "HOLD",
        "abort": True,
        "reason": reason,
    }, indent=2))
    return 1


def main() -> int:
    live = "--live" in sys.argv
    if (not live) or ("--dry-run" in sys.argv):
        dry_run()
        return 0
    try:
        preview_status, preview = _req(PREVIEW)
        proof_status, proof = _req(PROOF)
        d7 = ((proof.get("deterministic_pre_sign_proofs") or {}).get("D7_eip1559_next_block_determinism") or {})
        flare = d7.get("flare") if isinstance(d7, dict) else {}
        paid_mode = "--paid" in sys.argv
        bearer = (os.environ.get("KAELON_BEARER") or os.environ.get("KAELON_API_KEY") or "").strip()
        paid_status, paid, gate = None, {}, None
        if paid_mode:
            paid_headers = {"Authorization": "Bearer " + bearer} if bearer else None
            paid_status, paid = _req(PAID, headers=paid_headers)
            gate = paid.get("decision_gate") if isinstance(paid, dict) else None
        helicon_bps = None if not isinstance(flare, dict) else flare.get("max_abs_next_block_error_bps")
        allow = (
            preview_status == 200
            and proof_status == 200
            and helicon_bps == 0.0
            and paid_mode
            and paid_status == 200
            and isinstance(gate, dict)
            and str(gate.get("verdict") or "").upper() == "GO"
        )
        print(json.dumps({
            "ok": preview_status == 200 and proof_status == 200,
            "allow_fill": allow,
            "verdict": "GO" if allow else "HOLD",
            "preview_status": preview_status,
            "hazard_present": preview.get("hazard_present") if isinstance(preview, dict) else None,
            "ev_band": preview.get("ev_band") if isinstance(preview, dict) else None,
            "helicon_sae_error_bps": helicon_bps,
            "fee_law": None if not isinstance(flare, dict) else flare.get("fee_law"),
            "chain_id": 14,
            "block_number": 78092988,
            "paid_status": paid_status,
            "decision_gate": gate,
            "recheck_in_ms": (gate or {}).get("recheck_in_ms") if isinstance(gate, dict) else (preview.get("decision_deadline_ms") if isinstance(preview, dict) else None),
            "note": "Do not fill the Fely intent unless allow_fill is true. Paid firewall runs only with --paid.",
        }, indent=2))
        return 0
    except Exception as exc:  # noqa: BLE001 -- fail closed
        return hold(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
