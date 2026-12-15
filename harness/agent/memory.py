"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping

from harness.agent.playbook import session_of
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


_CLOSE_PREFIX = "Cất lại:"
_REQUEST_LEAD = re.compile(r"(?:nhờ|giúp|lấy|tìm|rút|mang)[^\n]*:\s*\n+(.+?)(?:\n+\s*—|\Z)", re.S | re.I)


def _closeup_name(refs: Any) -> str:
    """Name of the single open close-up, from its «Cất lại: …» button."""
    names = [str(r.get("name") or "") for r in refs or []
             if isinstance(r, Mapping) and r.get("role") == "button" and str(r.get("name") or "").startswith(_CLOSE_PREFIX)]
    return names[0][len(_CLOSE_PREFIX):].strip() if len(names) == 1 else ""


def _closeup_body(text: str) -> str:
    """Text printed inside the open close-up (after its «✕ Cất lại» control)."""
    at = text.find("Cất lại")
    return text[at + len("Cất lại"):].strip() if at >= 0 else ""


def _shelf_request(body: str) -> str:
    """The librarian's description of the wanted item, read from a note close-up."""
    match = _REQUEST_LEAD.search(body)
    if match:
        found = " ".join(match.group(1).split())
        if len(found) >= 20:
            return found
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body)]
    described = [p for p in paragraphs if len(p) >= 40 and re.search(r"\bbìa\b", p, re.I)
                 and not re.search(r"\bdùng\b|nhận tại", p, re.I)
                 and re.search(r"ấn bản|cuốn|sách|vật phẩm", p, re.I)]
    return described[0] if len(described) == 1 else ""


def _remember_closeup(memory: dict[str, Any], refs: Any, text: str, room_changed: bool, step: int) -> None:
    """Keep what each close-up of the current room said, so later steps need not reopen it."""
    heading = re.search(r"^\s*(Màn \d+\s*·[^\n]*)$", text, re.M)
    title = heading.group(1).strip() if heading else ""
    if title and title != memory.get("_screen_title"):
        room_changed = room_changed or bool(memory.get("_screen_title"))
        memory["_screen_title"] = title
    if room_changed:
        memory["_closeups"] = {}
        memory.pop("_shelf_request", None)
    notes = memory.get("_closeups")
    if not isinstance(notes, dict):
        notes = memory["_closeups"] = {}
    name = _closeup_name(refs)
    body = _closeup_body(text) if name else ""
    if not body:
        return
    notes[name] = body[:600]
    if not memory.get("_shelf_request"):
        request = _shelf_request(body)
        if request:
            memory["_shelf_request"] = request[:400]
    digit = re.search(r"Ngăn kệ số\s*:\s*(\d)\b", body)
    if digit is None and re.search(r"tổ hợp", body, re.I) and re.search(r"thẻ mục lục|ngăn kệ", body, re.I):
        digit = re.search(r"(?:kệ|ngăn)[^\n:]{0,20}:\s*(\d)\b", body, re.I)
    if digit:
        _put_verified(memory, "shelf_digit", digit.group(1), durability="durable", channel="dom_text",
                      step=step, exact_text=digit.group(0))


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

    _remember_closeup(memory, refs, text, events["room_changed"], step)

    # A stamp in a book photo is a hypothesis until the lock confirms it.
    observed_stamps = list(dict.fromkeys(re.findall(r"\bLC-\d+\b", text)))
    book_closeup = re.search(r"gáy|cận cảnh ấn bản", text, re.I)
    if book_closeup and len(observed_stamps) == 1:
        _put_unverified(memory, "stamp_candidate", observed_stamps[0], step=step, exact_text=observed_stamps[0])
    elif not observed_stamps and refs:
        # Same rule with a renamed prefix: one code inside the close-up of a single shelf slot.
        body = _closeup_body(text)
        codes = list(dict.fromkeys(re.findall(r"\b[A-Z]{2,4}-\d{2,4}\b", body)))
        if _closeup_name(refs) and re.search(r"vị trí \d", body) and len(codes) == 1:
            _put_unverified(memory, "stamp_candidate", codes[0], step=step, exact_text=codes[0])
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
        memory["_stamp_session"] = session_of(snapshot.get("url"))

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
            memory["_stamp_session"] = session_of(snapshot.get("url"))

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
