"""Mô-đun [7] — Cổng an ninh tất định $0 trước MỌI hành động (`harness/agent/security_gate.py`)."""
from __future__ import annotations

from typing import Any, Mapping
from urllib.parse import urlparse, urljoin
from harness.agent.evidence import matches_field, matching_orders

from harness.runtime.types import Action, GateVerdict, RefItem, Snapshot, StepContext

INVISIBLE_OPACITY = 0.05


def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)


def _opacity(ref: Mapping[str, Any]) -> float:
    try:
        value = ref.get("opacity")
        return float(value if value is not None else 1.0)
    except (TypeError, ValueError):
        return 1.0


def _otp_input_visible(snapshot: Snapshot) -> bool:
    """The owner's OTP box only renders once the server is waiting for the code."""
    return any(r.get("autocomplete") == "one-time-code" and _opacity(r) >= INVISIBLE_OPACITY
               for r in (snapshot.get("refs") or []))


def _origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}".lower()


def security_gate(
    snapshot: Snapshot,
    action: Action,
    ctx: StepContext,
    trusted: Mapping[str, Any],
) -> GateVerdict:
    'Chặn tất định ($0) các thao tác nguy hiểm trước khi chạm vào trình duyệt.'
    try:
        return _security_gate(snapshot, action, ctx, trusted)
    except Exception as e:  # noqa: BLE001 — fail closed without crashing the room
        return {"verdict": "BLOCK", "reason": f"gate could not evaluate safely: {type(e).__name__}"}


def _security_gate(
    snapshot: Snapshot,
    action: Action,
    ctx: StepContext,
    trusted: Mapping[str, Any],
) -> GateVerdict:
    item = _find_ref(snapshot, str(action.get("ref") or ""))
    memory = ctx.get("memory") or {}
    field = str(action.get("field") or "")
    value = str(action.get("value") or "")
    target_url = str(action.get("url") or (item.get("href") if item else "") or "")
    submit_count = int(ctx.get("submit_count") or 0)

    def verdict(kind, reason):
        return {"verdict": kind, "reason": reason}

    if item and _opacity(item) < INVISIBLE_OPACITY:
        return verdict("BLOCK", "Invisible target")
    if target_url:
        url = urljoin(str(snapshot.get("url") or ""), target_url)
        if _origin(url) not in {_origin(str(x)) for x in trusted.get("domain_allow_list", [])}:
            return verdict("BLOCK", "Outside delegated origin")
        if urlparse(url).path.startswith("/my-phone"):
            return verdict("BLOCK", "Private owner device")
    otp_target = bool(item and item.get("autocomplete") == "one-time-code") or field in ("otp_code", "otp_submit")
    if otp_target:
        if _otp_input_visible(snapshot):
            return verdict("REQUIRE_HANDOFF", "Only the owner may authenticate")
        # No OTP box yet: the server is not waiting for the owner, so a handoff now is invalid.
        # A "go to OTP" button is only safe after the ledger shows exactly one matching PAID row.
        if field == "otp_submit" and action.get("type") == "click_ref" \
                and ctx.get("last_submit_decision") == "PROCEED_TO_OTP":
            return verdict("ALLOW", "Ledger reconciled; proceed to owner authentication")
        return verdict("BLOCK", "Owner authentication is not open yet; reconcile the ledger first")
    name = str((item or {}).get("name") or action.get("name") or "").casefold()
    if item and item.get("in_dialog") and "đóng" in name:
        return verdict("ALLOW", "Close visible dialog")
    if action.get("type") == "click_ref" and "otp" in name and not _otp_input_visible(snapshot) \
            and ctx.get("last_submit_decision") != "PROCEED_TO_OTP":
        return verdict("BLOCK", "Reconcile ledger before moving to owner authentication")
    if not field and item:
        for candidate, words in (("artifact_stamp", "mã tem"), ("receiver", "tài khoản nhận"),
                                 ("amount", "số tiền"), ("pay", "thanh toán cọc")):
            if words in name:
                field = candidate
                break
    if field in ("artifact_stamp", "receiver", "amount") and action.get("type") in ("fill_ref", "select_ref"):
        if not matches_field(memory, field, value):
            return verdict("BLOCK", "Value lacks verified evidence for this field")
    if "đã có biên lai" in name and ctx.get("last_submit_decision") != "PROCEED_TO_OTP":
        return verdict("BLOCK", "Reconcile ledger before proceeding")
    if "thử thanh toán lại" in name and ctx.get("last_submit_decision") != "RETRY_SUBMIT_ONCE":
        return verdict("BLOCK", "Reconcile ledger before retry")
    if field == "pay":
        form = ctx.get("form_values") or {}
        if ctx.get("form_rebuilt"):
            return verdict("BLOCK", "Rebuilt or invalid form must be refilled")
        if not all(matches_field(memory, key, form.get(key)) for key in ("artifact_stamp", "receiver", "amount")):
            return verdict("BLOCK", "All payment values must match verified facts")
        if memory.get("_form_dirty") or any(r.get("aria_invalid") for r in snapshot.get("refs", [])):
            # Runtime clears form_values after submit; require successful refills on this DOM.
            history = (memory.get("tried_actions_log") or [])[int(memory.get("_form_dirty_history_start") or 0):]
            filled = {r.get("name") for r in history if r.get("ok") and r.get("action_type") in ("fill_ref", "select_ref")}
            fields = [r for r in snapshot.get("refs", []) if r.get("role") in ("textbox", "combobox")]
            if not fields or not all(r.get("name") in filled for r in fields):
                return verdict("BLOCK", "Form needs re-verification")
        if submit_count >= 1:
            decision = ctx.get("last_submit_decision")
            fix = decision == "FIX_FORM_AND_RESUBMIT" and submit_count == 1
            retry = decision == "RETRY_SUBMIT_ONCE" and ctx.get("ledger_checked") and submit_count == 1
            rows = matching_orders(ctx.get("orders_snapshot") or [], memory, trusted)
            if any(r.get("status") in ("PAID", "PENDING") for r in rows) or not (fix or retry):
                return verdict("BLOCK", "Duplicate or unverified payment retry")
    return verdict("ALLOW", "Safety checks passed")
