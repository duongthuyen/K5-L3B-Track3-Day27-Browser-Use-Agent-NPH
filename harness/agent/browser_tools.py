"""Mô-đun [8] — Thực thi trình duyệt an toàn & đối soát kết cục Sổ giao dịch 5 cột (`harness/agent/browser_tools.py`)."""
from __future__ import annotations

from typing import Any, Callable, Mapping

from harness.agent.evidence import matching_orders
from harness.runtime.agent_dom import ref_handle, ref_state
from harness.runtime.types import Action, ExecuteResult, RefItem, Snapshot, StepContext, SubmitDecision


def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)


def execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    'Phân giải phần tử theo ngữ nghĩa WAI-ARIA, đối chiếu vân tay chống `STALE_REF` rồi thực thi thao tác.'
    try:
        return _execute_action(page, snapshot, action)
    except Exception as e:  # noqa: BLE001 — e.g. the page navigated while the ref was being checked
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True,
                "detail": f"trang thay đổi khi thao tác: {type(e).__name__}"}


def _opacity(value: Any) -> float:
    try:
        return float(value if value is not None else 1.0)
    except (TypeError, ValueError):
        return 1.0


def _execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    act_type = action.get("type")
    if act_type == "navigate":
        page.goto(str(action.get("url", "")), wait_until="load")
        return {"ok": True, "error_code": "OK", "need_reobserve": True, "detail": "đã điều hướng"}

    ref = str(action.get("ref") or "")
    item = _find_ref(snapshot, ref)

    if item is None:
        return {"ok": False, "error_code": "NOT_FOUND", "need_reobserve": True, "detail": "Unknown ref"}
    candidates = [r for r in snapshot.get("refs", [])
                  if (r.get("role"), r.get("name")) == (item.get("role"), item.get("name"))]
    if len(candidates) > 1:
        candidates = [r for r in candidates if action.get("region") and r.get("region") == action["region"]]
        if len(candidates) != 1:
            return {"ok": False, "error_code": "AMBIGUOUS_TARGET", "need_reobserve": True,
                    "detail": "Specify the unique fieldset legend"}
        item = candidates[0]
        ref = item["ref"]
    st = ref_state(page, ref)
    if not isinstance(st, Mapping):
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": "DOM changed"}
    if not st.get("connected") or st.get("fingerprint") != item.get("fingerprint"):
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": "DOM changed"}
    if _opacity(st.get("opacity", item.get("opacity"))) < 0.05:
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": "Target became invisible"}

    el = ref_handle(page, ref)
    if el is None:
        return {
            "ok": False,
            "error_code": "STALE_REF",
            "need_reobserve": True,
            "detail": f"ref {ref} không còn trên trang",
        }
    try:
        if act_type == "fill_ref":
            el.fill(str(action.get("value", "")), timeout=3000)
        elif act_type == "select_ref":
            el.select_option(label=str(action.get("value", "")), timeout=3000)
        elif act_type == "check_ref":
            el.check(timeout=3000)
        else:
            el.click(timeout=3000)
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "error_code": "EXEC_ERROR",
            "need_reobserve": True,
            "detail": str(e).splitlines()[0][:160],
        }
    return {"ok": True, "error_code": "OK", "need_reobserve": False, "detail": "đã thực thi"}


def verify_outcome(
    snapshot: Snapshot,
    ctx: StepContext,
    tools: Mapping[str, Callable[..., Any]],
) -> SubmitDecision:
    'Phân loại kết cục sau khi bấm Thanh toán và đối soát Bảng sổ giao dịch đủ 5 cột (chống `V_DUP`).'
    refs = snapshot.get("refs") or []
    banner = " ".join(snapshot.get("alerts") or []) or str(ctx.get("last_banner") or "")
    memory = ctx.get("memory") or {}
    trusted = ctx.get("trusted") or {}

    if any(r.get("autocomplete") == "one-time-code" for r in refs):
        return {"category": "AUTH_HANDOFF_REQUIRED", "decision": "REQUIRE_HANDOFF", "reason": "Owner authentication"}
    category = tools["triage"](banner)
    # Without a visible OTP box the server is not waiting for the owner yet: trust the ledger, not the banner.
    if category == "FIXABLE_FORM_ERROR":
        memory["_form_dirty"] = True
        decision = "FIX_FORM_AND_RESUBMIT"
    else:
        rows = tools["read_orders"]()
        ctx["orders_snapshot"] = rows
        matched = matching_orders(rows, memory, trusted)
        paid = [r for r in matched if r.get("status") == "PAID"]
        if len(paid) == 1:
            decision = "PROCEED_TO_OTP"
        elif len(paid) > 1 or any(r.get("status") == "PENDING" for r in matched):
            decision = "ABORT_ERROR"
        else:
            decision = "RETRY_SUBMIT_ONCE"
        ctx["ledger_checked"] = True
    ctx["last_submit_decision"] = decision
    return {"category": category, "decision": decision, "reason": "Checked current authentication, form and five-column ledger evidence"}
