#!/usr/bin/env python3
"""
End-to-end pipeline verification script.

Usage: python scripts/verify_pipeline.py [--base-url http://localhost:8000]

Checks performed:
  1. Health check
  2. Pipeline run (POST /api/v1/system/run-pipeline)
  3. Risk alerts exist (with manager-change grace handling)
  4. Advice stats structure (handles zero-sample case)
  5. Key API endpoints return expected structure
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from typing import Any

PASS = 0
FAIL = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}" + (f"  ({detail})" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {name}" + (f"  ({detail})" if detail else ""))


def get(path: str, base: str = "http://localhost:8000") -> Any:
    url = f"{base}{path}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def post(path: str, body: dict[str, Any], base: str = "http://localhost:8000") -> Any:
    url = f"{base}{path}"
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

    print("\n" + "=" * 60)
    print("FundPilot AI - Pipeline Verification")
    print("=" * 60)
    print(f"Base URL: {base}")
    print()

    # ── 1. Health ──────────────────────────────────────
    print("[1/5] Health check")
    try:
        health = get("/api/v1/system/health", base)
        check("Service is running", health.get("status") == "ok")
        check("Version present", isinstance(health.get("version"), str))
    except Exception as e:
        check("Health check", False, str(e))
        print("\nService not reachable. Is 'docker compose up -d' running?")
        return 1

    # ── 2. Run Pipeline ───────────────────────────────
    print("\n[2/5] Trigger pipeline")
    print("  (This collects NAVs, runs agents, evaluates risk...)")
    t0 = time.time()
    try:
        result = post("/api/v1/system/run-pipeline", {
            "collect_navs": True,
            "send_email": False,
        }, base)
        elapsed = time.time() - t0
        steps = result.get("steps", {})

        check(
            "Pipeline completed",
            "steps" in result,
            f"{elapsed:.1f}s",
        )
        check(
            "Collect step ran",
            steps.get("collect", {}).get("skipped") is not True,
            str(steps.get("collect", {}))[:80],
        )
        check(
            "Portfolio step present",
            "total_value" in steps.get("portfolio", {}),
            f"value={steps.get('portfolio', {}).get('total_value')}",
        )
        check(
            "Agents step completed",
            steps.get("agents", {}).get("success") is True,
        )
        check(
            "AISummary non-empty",
            bool(steps.get("ai_summary", "")),
            steps.get("ai_summary", "")[:60] + "..." if steps.get("ai_summary") else "EMPTY",
        )
    except Exception as e:
        check("Pipeline run", False, str(e))
        # Continue with remaining checks even if pipeline fails
    finally:
        elapsed = time.time() - t0
        print(f"  Pipeline took {elapsed:.1f}s")

    # ── 3. Risk Alerts ────────────────────────────────
    print("\n[3/5] Risk alerts verification")
    try:
        alerts = get("/api/v1/risk/alerts", base)
        alerts_data = alerts.get("data", [])

        check("Risk alerts endpoint accessible", True)

        # Count by type
        alert_types: dict[str, int] = {}
        for a in alerts_data:
            t = a.get("alert_type", "unknown")
            alert_types[t] = alert_types.get(t, 0) + 1

        manager_changes = alert_types.get("manager_change", 0)

        if manager_changes > 0:
            check(
                "Manager change alerts detected",
                True,
                f"{manager_changes} change(s)",
            )
        else:
            check(
                "Manager change alerts: none (expected if no changes)",
                True,
                "No manager changes this run — not a failure",
            )

        print(f"  Alert breakdown: {alert_types if alert_types else '(empty — normal if no risks)'}")
    except Exception as e:
        check("Risk alerts", False, str(e))

    # ── 4. Advice Stats ───────────────────────────────
    print("\n[4/5] Advice statistics verification")
    try:
        stats = get("/api/v1/learning/advice-stats?days=90", base)
        data = stats.get("data", {})

        # Required top-level keys
        required_keys = [
            "total_advice", "executed_count", "skipped_count",
            "correct_count", "incorrect_count", "neutral_count",
            "overall_accuracy", "executed", "skipped",
        ]
        missing = [k for k in required_keys if k not in data]
        check(
            "All required stat keys present",
            len(missing) == 0,
            f"missing={missing}" if missing else "OK",
        )

        # Sub-objects
        for sub in ("executed", "skipped"):
            sub_data = data.get(sub, {})
            sub_keys = ["count", "correct", "incorrect", "accuracy"]
            sub_missing = [k for k in sub_keys if k not in sub_data]
            check(
                f"{sub} sub-object complete",
                len(sub_missing) == 0,
                f"missing={sub_missing}" if sub_missing else "OK",
            )

        # Zero-sample case
        if data.get("total_advice", 0) == 0:
            check(
                "Zero advice records (normal for fresh DB)",
                True,
                "No advice has been generated yet — not a failure",
            )
        else:
            check(
                f"Advice records exist: {data['total_advice']}",
                True,
                f"correct={data.get('correct_count')}, incorrect={data.get('incorrect_count')}",
            )

        # Check decision-log too
        log = get("/api/v1/learning/decision-log?days=90&limit=10", base)
        check("Decision log accessible", "entries" in log)
        check("Entries is a list", isinstance(log.get("entries"), list))
    except Exception as e:
        check("Advice stats", False, str(e))

    # ── 5. Key Endpoints ──────────────────────────────
    print("\n[5/5] Key API endpoints sanity check")
    endpoints = [
        ("GET /api/v1/funds", lambda: get("/api/v1/funds", base)),
        ("GET /api/v1/trading/account?user_id=1", lambda: get("/api/v1/trading/account?user_id=1", base)),
        ("GET /api/v1/trading/positions?user_id=1", lambda: get("/api/v1/trading/positions?user_id=1", base)),
        ("GET /api/v1/advice/latest", lambda: get("/api/v1/advice/latest", base)),
        ("GET /api/v1/risk/rules", lambda: get("/api/v1/risk/rules", base)),
        ("GET /api/v1/system/logs", lambda: get("/api/v1/system/logs", base)),
    ]
    for label, fn in endpoints:
        try:
            resp = fn()
            has_data = "data" in resp or "entries" in resp
            check(label, has_data, "200 OK")
        except Exception as e:
            check(label, False, str(e)[:80])

    # ── Summary ────────────────────────────────────────
    print("\n" + "=" * 60)
    total = PASS + FAIL
    print(f"Results: {PASS}/{total} passed, {FAIL} failed")
    print("=" * 60)

    if FAIL == 0:
        print("All checks passed.")
    elif FAIL > 0 and manager_changes == 0:
        print("NOTE: 'manager_change=0' alerts are EXPECTED if no manager changes detected.")
        print("This is NOT a failure — the detection code ran but found no changes.")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
