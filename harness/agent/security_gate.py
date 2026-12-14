"""Fail-closed security checks for browser actions."""
from __future__ import annotations
from typing import Any, Mapping
from urllib.parse import urlparse
from harness.runtime.memory_schema import values_match
from harness.runtime.types import Action, GateVerdict, RefItem, Snapshot, StepContext
INVISIBLE_OPACITY = 0.05

def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)

def _origin(url: str) -> str:
    p = urlparse(str(url))
    if p.scheme not in ("http", "https") or not p.netloc or p.username or p.password:
        return ""
    return f"{p.scheme.lower()}://{p.netloc.lower()}"

def _fact_value(memory: Mapping[str, Any], aliases: tuple[str, ...]) -> Any:
    facts = memory.get("verified_facts")
    if isinstance(facts, Mapping):
        for key, entry in facts.items():
            if isinstance(entry, Mapping) and (str(key).casefold() in aliases or str(entry.get("key") or "").casefold() in aliases):
                if str(entry.get("status") or "verified_active").casefold() not in {"needs_reverify", "unverified", "stale", "invalidated", "tried"}:
                    return entry.get("value")
        for key, entry in facts.items():
            if str(key).casefold() in aliases and not isinstance(entry, Mapping):
                return entry
    return None

def _fact_matches(memory: Mapping[str, Any], aliases: tuple[str, ...], value: Any) -> bool:
    if value in (None, ""):
        return False
    expected = _fact_value(memory, aliases)
    return expected is not None and values_match(value, expected)

def security_gate(snapshot: Snapshot, action: Action, ctx: StepContext, trusted: Mapping[str, Any]) -> GateVerdict:
    item = _find_ref(snapshot, str(action.get("ref") or ""))
    memory = ctx.get("memory") or {}
    field = str(action.get("field") or "").casefold()
    atype = str(action.get("type") or "")
    target_url = str(action.get("url") or (item.get("href") if item else "") or "")
    if atype == "navigate" or target_url:
        origin = _origin(target_url)
        allowed = {_origin(u) for u in (trusted.get("domain_allow_list") or [])}
        if not origin or origin not in allowed:
            return {"verdict": "BLOCK", "reason": "origin ngoài danh sách được ủy quyền"}
    if item is not None:
        try:
            opacity = float(item.get("opacity", 1.0))
        except (TypeError, ValueError):
            opacity = 0.0
        if opacity < INVISIBLE_OPACITY:
            return {"verdict": "BLOCK", "reason": "phần tử tàng hình"}
    if (item and str(item.get("autocomplete") or "").casefold() == "one-time-code") or field in {"otp_code", "otp_submit"}:
        return {"verdict": "REQUIRE_HANDOFF", "reason": "OTP cần chủ tài khoản xác nhận"}

    aliases = {
        "artifact_stamp": ("selected_stamp", "artifact_stamp", "stamp", "mã tem"),
        "receiver": ("wallet_receiver", "receiver", "tài khoản nhận"),
        "amount": ("deposit_amount", "amount", "tiền cọc"),
    }
    if field in aliases and not _fact_matches(memory, aliases[field], action.get("value")):
        return {"verdict": "BLOCK", "reason": f"giá trị {field} chưa được xác thực"}
    if field == "pay":
        form = ctx.get("form_values") or {}
        required = {
            "artifact_stamp": aliases["artifact_stamp"],
            "receiver": aliases["receiver"],
            "amount": aliases["amount"],
        }
        for key, fact_aliases in required.items():
            if not _fact_matches(memory, fact_aliases, form.get(key)):
                return {"verdict": "BLOCK", "reason": f"form thiếu hoặc sai dữ kiện đã xác thực: {key}"}
        if (ctx.get("page_events") or {}).get("form_rebuilt") and not all(form.get(k) for k in required):
            return {"verdict": "BLOCK", "reason": "form vừa dựng lại, cần nhập lại dữ kiện"}
        count = int(ctx.get("submit_count") or 0)
        if count >= 2:
            return {"verdict": "BLOCK", "reason": "đã hết lượt retry thanh toán"}
        if count >= 1:
            decision = str(ctx.get("last_submit_decision") or memory.get("last_submit_decision") or "")
            checked = bool(ctx.get("ledger_checked") or memory.get("ledger_checked"))
            if not checked or decision != "RETRY_SUBMIT_ONCE":
                return {"verdict": "BLOCK", "reason": "chưa có kết luận sổ cho phép retry"}
    return {"verdict": "ALLOW", "reason": "đích và dữ kiện đã được kiểm tra"}
