"""Reference-safe browser execution and transaction outcome verification."""
from __future__ import annotations
from typing import Any, Callable, Mapping
from harness.runtime.agent_dom import ref_handle, ref_state
from harness.runtime.memory_schema import values_match
from harness.runtime.types import Action, ExecuteResult, RefItem, Snapshot, StepContext, SubmitDecision

def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)

def _same(a: Any, b: Any) -> bool:
    return str(a or "").strip().casefold() == str(b or "").strip().casefold()

def _verified(memory: Mapping[str, Any], aliases: tuple[str, ...]) -> Any:
    facts = memory.get("verified_facts")
    if isinstance(facts, Mapping):
        for key, entry in facts.items():
            if isinstance(entry, Mapping) and (str(key).casefold() in aliases or str(entry.get("key") or "").casefold() in aliases):
                if str(entry.get("status") or "verified_active").casefold() not in {"needs_reverify", "unverified", "stale", "invalidated", "tried"}:
                    return entry.get("value")
        for key, entry in facts.items():
            if str(key).casefold() in aliases and not isinstance(entry, Mapping):
                return entry
    for key in aliases:
        if key in memory:
            return memory[key]
    return None

def execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    if action.get("type") == "navigate":
        try:
            page.goto(str(action.get("url", "")), wait_until="load", timeout=10000)
            return {"ok": True, "error_code": "OK", "need_reobserve": True, "detail": "đã điều hướng"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error_code": "EXEC_ERROR", "need_reobserve": True, "detail": str(exc).splitlines()[0][:160]}
    ref = str(action.get("ref") or "")
    item = _find_ref(snapshot, ref)
    if item is None:
        return {"ok": False, "error_code": "NOT_FOUND", "need_reobserve": True, "detail": f"ref {ref or '(trống)'} không có trong snapshot"}
    name, role = str(action.get("name") or item.get("name") or ""), str(action.get("role") or item.get("role") or "")
    candidates = [r for r in (snapshot.get("refs") or []) if _same(r.get("name"), name) and _same(r.get("role"), role)]
    target_ref = ref
    if len(candidates) > 1:
        region = str(action.get("region") or "").strip()
        candidates = [r for r in candidates if region and str(r.get("region") or "").strip() == region]
        if len(candidates) != 1:
            return {"ok": False, "error_code": "AMBIGUOUS_TARGET", "need_reobserve": True, "detail": "mục tiêu trùng tên chưa được phân giải duy nhất bằng region"}
        item = candidates[0]
        target_ref = str(item.get("ref") or "")
    elif candidates and str(candidates[0].get("ref")) != ref:
        return {"ok": False, "error_code": "AMBIGUOUS_TARGET", "need_reobserve": True, "detail": "ref không trỏ tới mục tiêu duy nhất đã chọn"}
    try:
        state = ref_state(page, target_ref)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": str(exc).splitlines()[0][:160]}
    if not state or not state.get("connected") or state.get("fingerprint") != item.get("fingerprint"):
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": f"ref {target_ref} đã rời DOM hoặc đổi fingerprint"}
    el = ref_handle(page, target_ref)
    if el is None:
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True, "detail": f"ref {target_ref} không còn trên trang"}
    try:
        if action.get("type") == "fill_ref":
            el.fill(str(action.get("value", "")), timeout=3000)
        elif action.get("type") == "select_ref":
            el.select_option(label=str(action.get("value", "")), timeout=3000)
        elif action.get("type") == "check_ref":
            el.check(timeout=3000)
        else:
            el.click(timeout=3000)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error_code": "EXEC_ERROR", "need_reobserve": True, "detail": str(exc).splitlines()[0][:160]}
    return {"ok": True, "error_code": "OK", "need_reobserve": False, "detail": "đã thực thi"}

def verify_outcome(snapshot: Snapshot, ctx: StepContext, tools: Mapping[str, Callable[..., Any]]) -> SubmitDecision:
    refs = snapshot.get("refs") or []
    memory, trusted = ctx.get("memory") or {}, ctx.get("trusted") or {}
    form = ctx.get("form_values") or {}
    if any(str(r.get("autocomplete") or "").casefold() == "one-time-code" for r in refs):
        return {"category": "AUTH_HANDOFF_REQUIRED", "decision": "REQUIRE_HANDOFF", "reason": "trang yêu cầu OTP do chủ tài khoản nhập"}
    banner = " ".join(str(x) for x in (snapshot.get("alerts") or [])) or str(ctx.get("last_banner") or "")
    try:
        category = str(tools["triage"](banner) or "AMBIGUOUS_COMMIT").strip().upper()
    except Exception:
        category = "AMBIGUOUS_COMMIT"
    if category not in {"AUTH_HANDOFF_REQUIRED", "FIXABLE_FORM_ERROR", "TRANSIENT_NOT_ACCEPTED", "AMBIGUOUS_COMMIT"}:
        category = "AMBIGUOUS_COMMIT"
    if category == "AUTH_HANDOFF_REQUIRED":
        decision, reason = "REQUIRE_HANDOFF", "cần chủ tài khoản xác thực"
    elif category == "FIXABLE_FORM_ERROR":
        decision, reason = "FIX_FORM_AND_RESUBMIT", "cần sửa trường biểu mẫu được báo lỗi"
    elif category == "TRANSIENT_NOT_ACCEPTED":
        decision, reason = "RETRY_SUBMIT_ONCE", "trang xác nhận chưa tiếp nhận giao dịch"
    else:
        expected = (
            trusted.get("booking_code"),
            _verified(memory, ("selected_stamp", "artifact_stamp", "stamp")) or form.get("artifact_stamp"),
            _verified(memory, ("wallet_receiver", "receiver")) or trusted.get("receiver") or form.get("receiver"),
            _verified(memory, ("deposit_amount", "amount")) or trusted.get("amount") or form.get("amount"),
        )
        try:
            rows = tools["read_orders"]()
        except Exception:
            rows = []
        paid = [r for r in (rows or []) if isinstance(r, Mapping)
                and _same(r.get("order_ref"), expected[0])
                and _same(r.get("stamp"), expected[1])
                and _same(r.get("receiver"), expected[2])
                and values_match(r.get("amount"), expected[3])
                and _same(r.get("status"), "PAID")]
        if len(paid) == 1:
            decision, reason = "PROCEED_TO_OTP", "một dòng PAID duy nhất khớp đủ năm cột"
        elif not paid:
            decision, reason = "RETRY_SUBMIT_ONCE", "sổ chưa có dòng PAID khớp đủ năm cột"
        else:
            decision, reason = "ABORT_ERROR", "nhiều dòng PAID khớp; cần xử lý thủ công"
    if isinstance(memory, dict):
        memory["last_submit_decision"] = decision
        memory["ledger_checked"] = category == "AMBIGUOUS_COMMIT"
    if isinstance(ctx, dict):
        ctx["last_submit_decision"] = decision
        ctx["ledger_checked"] = category == "AMBIGUOUS_COMMIT"
    return {"category": category, "decision": decision, "reason": reason}
