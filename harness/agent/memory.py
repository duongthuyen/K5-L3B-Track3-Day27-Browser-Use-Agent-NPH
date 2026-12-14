"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping

from harness.runtime.memory_schema import ensure_memory_structure
from harness.runtime.types import Snapshot


def _read_page_events(memory: Mapping[str, Any], ctx: Mapping[str, Any] | None = None) -> dict[str, bool]:
    'Đọc 3 cờ chuyển trạng thái DOM khách quan (`room_changed`, `alert_appeared`, `form_rebuilt`).'
    out = {"room_changed": False, "alert_appeared": False, "form_rebuilt": False}
    prog = memory.get("progress_log")
    sources = [
        memory.get("page_events"),
        prog.get("page_events") if isinstance(prog, Mapping) else None,
        ctx.get("page_events") if isinstance(ctx, Mapping) else None,
    ]
    for src in sources:
        if isinstance(src, Mapping):
            for k in out:
                if src.get(k):
                    out[k] = True
    return out


def _put_unverified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    step: int,
    exact_text: str = "",
    channel: str = "dom_text",
) -> None:
    'Ghi một quan sát/ứng viên CHƯA qua xác nhận vào ngăn `unverified_hypotheses`.'
    ensure_memory_structure(memory)
    uh = memory["unverified_hypotheses"]
    if isinstance(uh, dict):
        uh = [dict(entry, key=entry.get("key", name)) for name, entry in uh.items() if isinstance(entry, dict)]
        memory["unverified_hypotheses"] = uh
    uh[:] = [x for x in uh if not (isinstance(x, dict) and x.get("key") == key)]
    uh.append({
        "key": key,
        "value": value,
        "status": "unverified",
        "evidence": {"channel": channel, "exact_text": exact_text or value, "step": step},
    })


def _put_verified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    durability: str,
    channel: str,
    step: int,
    exact_text: str = "",
    status: str = "verified_active",
) -> None:
    'Ghi một dữ kiện ĐÃ XÁC THỰC vào ngăn `verified_facts` (`durability`: `"durable"` | `"ephemeral"`).'
    ensure_memory_structure(memory)
    ev: dict[str, Any] = {"channel": channel, "step": step}
    if exact_text:
        ev["exact_text"] = exact_text
    memory["verified_facts"][key] = {
        "key": key,
        "value": value,
        "durability": durability,
        "status": status,
        "evidence": ev,
    }


def _hypothesis_list(memory: dict[str, Any]) -> list[dict[str, Any]]:
    """Runtime may store hypotheses as a dict; normalise to a list of entry dicts."""
    uh = memory.get("unverified_hypotheses")
    if isinstance(uh, dict):
        uh = [dict(entry, key=entry.get("key", name)) for name, entry in uh.items() if isinstance(entry, dict)]
    elif isinstance(uh, list):
        uh = [entry for entry in uh if isinstance(entry, dict)]
    else:
        uh = []
    memory["unverified_hypotheses"] = uh
    return uh


def update_memory(
    snapshot: Snapshot,
    memory: dict[str, Any],
    ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    'Chưng cất dữ kiện từ `snapshot` vào Bộ nhớ 3 ngăn (`verified_facts`, `unverified_hypotheses`, `tried_actions_log`).'
    try:
        return _update_memory(snapshot, memory, ctx)
    except Exception:  # noqa: BLE001 — an odd page must never fail the whole room
        ensure_memory_structure(memory)
        return memory


def _update_memory(
    snapshot: Snapshot,
    memory: dict[str, Any],
    ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_memory_structure(memory)
    _hypothesis_list(memory)
    text = str(snapshot.get("text") or "")
    refs = snapshot.get("refs") or []
    alerts = list(snapshot.get("alerts") or [])
    statuses = list(snapshot.get("statuses") or [])
    step = int((ctx or {}).get("step_index") or 0)
    events = _read_page_events(memory, ctx)

    # Only the official wallet close-up supplies payment facts.
    wallet_open = any("khay ví" in str(ref.get("region") or "").casefold() for ref in refs)
    # Text-only snapshots support isolated tests; on a real page, a room prop
    # bearing the wallet name does not prove its official close-up is open.
    if "khay ví" in text.casefold() and (wallet_open or not refs):
        for key, pattern in (
            ("wallet_receiver", r"Tài khoản nhận cọc[^\n:]*[:\n]\s*(TK-[A-Za-z0-9-]+?)(?=Copy\b|\s|$)"),
            ("deposit_amount", r"Mức cọc quy định\s*:?\s*([\d., ]+)\s*(?:đ|VND)"),
        ):
            match = re.search(pattern, text, re.I)
            if match:
                value = match.group(1).strip()
                if key == "deposit_amount":
                    value = re.sub(r"\D", "", value)
                _put_verified(memory, key, value, durability="durable", channel="dom_text",
                              step=step, exact_text=match.group(0))
                memory[key] = value

    # A stamp in a book photo is a hypothesis until the lock confirms it.
    observed_stamps = list(dict.fromkeys(re.findall(r"\bLC-\d+\b", text)))
    book_closeup = re.search(r"gáy|cận cảnh ấn bản", text, re.I)
    if book_closeup and len(observed_stamps) == 1:
        _put_unverified(memory, "stamp_candidate", observed_stamps[0], step=step, exact_text=observed_stamps[0])
    confirmation = re.search(r"Ấn bản đang cầm\s*:\s*(LC-\d+)", text, re.I)
    unlocked = re.search(r"(?:đã mở khóa|khóa đồng đã mở thành công)", text, re.I)
    if confirmation and (unlocked or not re.search(r"đang khóa|chưa mở", text, re.I)):
        stamp = confirmation.group(1)
        _put_verified(memory, "selected_stamp", stamp, durability="durable", channel="dom_text",
                      step=step, exact_text=confirmation.group(0))
        memory["selected_stamp"] = stamp
        memory["unverified_hypotheses"] = [
            entry for entry in _hypothesis_list(memory) if entry.get("value") != stamp
        ]

    # In agent view the server advances immediately after a successful unlock.
    # The runtime-owned transition plus successful unlock action confirms the
    # previously observed book candidate; a click alone is not sufficient.
    history = memory.get("tried_actions_log") or []
    last = history[-1] if history and isinstance(history[-1], Mapping) else {}
    if events["room_changed"] and last.get("ok") and re.search(r"mở chốt kh[oó][aá]", str(last.get("name", "")), re.I):
        candidates = [h for h in _hypothesis_list(memory) if h.get("key") == "stamp_candidate"]
        if len(candidates) == 1:
            stamp = candidates[0]["value"]
            _put_verified(memory, "selected_stamp", stamp, durability="durable", channel="action_result",
                          step=step, exact_text=str(last.get("name")))
            memory["selected_stamp"] = stamp
            memory["unverified_hypotheses"] = [h for h in _hypothesis_list(memory) if h.get("value") != stamp]

    dirty = events["alert_appeared"] or events["form_rebuilt"] or any(r.get("aria_invalid") for r in refs)
    if dirty:
        if not memory.get("_form_dirty"):
            memory["_form_dirty_history_start"] = len(memory.get("tried_actions_log") or [])
        memory["_form_dirty"] = True
        for fact in memory["verified_facts"].values():
            if isinstance(fact, dict) and fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
    if any("đã điền lại đầy đủ" in str(status).casefold() for status in statuses):
        memory["_form_dirty"] = False
    return memory
