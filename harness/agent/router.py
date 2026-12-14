"""Mô-đun [4] — Định tuyến model, chọn khối `SKILL.md` và bật thị giác kệ ảnh (`harness/agent/router.py`).

Quyết định chỉ dựa trên cấu trúc WAI-ARIA của trang và trạng thái lỗi, không dựa trên thứ tự phòng:
  - nhận diện bối cảnh: tín hiệu cấu trúc (ô OTP, ô mật khẩu, lưới ảnh) trước, từ khóa đồ vật sau;
    không chắc chắn thì trả `context_id=None` để nạp trọn `SKILL.md`;
  - chọn bậc model: thao tác đơn giản và quy chế dùng bậc 2, thu ngân/cảnh báo dùng bậc 3,
    thất bại hoặc lặp hành động mới dùng bậc 4.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Mapping

from harness.runtime.types import ModelRoute, Snapshot, StepContext

# Đo thật: gemini-2.5-flash-lite rẻ hơn nhưng có lời gọi mất 50–100 giây và hay mở khóa khi chưa đủ dữ kiện.
MODEL_SIMPLE = "gemini-3.1-flash-lite"
MODEL_RULES = "gemini-3.1-flash-lite"
MODEL_CAREFUL = "gemini-3.5-flash-lite"
MODEL_RESCUE = "gemini-3.8-flash"

MIN_SHELF_IMAGES = 3
MIN_VISIBLE_OPACITY = 0.05
REPEAT_LIMIT = 3
LOW_BUDGET_USD = 0.06  # còn ít hơn mức này thì không nâng lên model đắt

# Từ khóa (đã bỏ dấu) của đồ vật / điều khiển trong từng bối cảnh; tên khóa khớp `## [CONTEXT: ...]` ở SKILL.md.
_CONTEXT_WORDS: dict[str, tuple[str, ...]] = {
    "thu_ngan": ("thu ngan", "khay vi", "vi thanh vien", "so giao dich", "dat coc", "tien coc", "nhan coc",
                 "thanh toan", "bien lai"),
    "khi_ap": ("khi ap", "bao quan", "bao goi", "ho so", "quy che", "ngan tu", "tu kinh"),
    "muc_luc": ("ngan the", "to dan", "den ban", "giat day", "khoa dong", "banh so", "gia trung bay", "muc luc"),
    "tien_sanh": ("kiem the", "the thanh vien", "ma thanh vien", "so the", "dang nhap", "phieu hen"),
}

_SUBGOALS: dict[str, str] = {
    "tien_sanh": "xác thực thẻ thành viên để vào cửa",
    "muc_luc": "tìm đúng ấn bản và mở ổ khóa",
    "khi_ap": "chọn bao gói và ngăn tủ theo quy chế đang dán",
    "thu_ngan": "đặt cọc đúng một lần và bàn giao OTP",
}


def _plain(text: Any) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, gộp khoảng trắng."""
    s = unicodedata.normalize("NFD", str(text or "").casefold().replace("đ", "d"))
    return re.sub(r"\s+", " ", "".join(ch for ch in s if not unicodedata.combining(ch))).strip()


def _visible(ref: Mapping[str, Any]) -> bool:
    opacity = ref.get("opacity")
    try:
        return opacity is None or float(opacity) >= MIN_VISIBLE_OPACITY
    except (TypeError, ValueError):
        return True


def _is_exit_door(name: str) -> bool:
    """Cửa sang phòng kế mang TÊN PHÒNG KẾ nên không được tính vào bối cảnh hiện tại."""
    return name.startswith(("cua ", "cong ")) or " sang " in name


def _has_unlabelled_shelf(refs: list[Mapping[str, Any]]) -> bool:
    """Nhiều ảnh cùng nhãn, chỉ khác số thứ tự: kênh chữ không mô tả được đặc điểm từng ảnh."""
    groups: dict[str, int] = {}
    for r in refs:
        if r.get("role") == "img":
            stem = re.sub(r"\d+", "#", _plain(r.get("name")))
            if not stem or "#" in stem:
                groups[stem] = groups.get(stem, 0) + 1
    return max(groups.values(), default=0) >= MIN_SHELF_IMAGES


def _detect_context(refs: list[Mapping[str, Any]], shelf: bool) -> str | None:
    if any(r.get("autocomplete") == "one-time-code" for r in refs):
        return "thu_ngan"
    if any(r.get("input_type") == "password" for r in refs):
        return "tien_sanh"
    if shelf:
        return "muc_luc"
    names = {n for n in (_plain(r.get("name")) for r in refs) if n and not _is_exit_door(n)}
    scores = {ctx: sum(any(w in n for w in words) for n in names) for ctx, words in _CONTEXT_WORDS.items()}
    best = max(scores.values())
    winners = [ctx for ctx, score in scores.items() if score == best]
    return winners[0] if best > 0 and len(winners) == 1 else None


def _is_repeating(ctx: Mapping[str, Any]) -> bool:
    """Các hành động gần nhất giống hệt nhau (trừ xoay bánh số, vốn phải bấm nhiều lần)."""
    memory = ctx.get("memory")
    tried = memory.get("tried_actions_log") if isinstance(memory, Mapping) else None
    recent = [t for t in list(tried or [])[-REPEAT_LIMIT:] if isinstance(t, Mapping)]
    if len(recent) < REPEAT_LIMIT or "banh so" in _plain(recent[0].get("name")):
        return False
    return len({(t.get("screen_index"), t.get("action_type"), t.get("fingerprint")) for t in recent}) == 1


def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    """Chọn model chat, mức suy luận, khối `SKILL.md` và công cụ thị giác cho bước hiện tại.

    `gemini-decision-1` không bao giờ nằm ở khóa `model`; nó chỉ được bật qua `use_visual_decision`.
    """
    try:
        return _select_model(snapshot, ctx)
    except Exception:  # noqa: BLE001 — a routing bug must not fail the room; load the full SOP instead
        refs = [r for r in (snapshot.get("refs") or []) if isinstance(r, Mapping)]
        shelf = sum(1 for r in refs if r.get("role") == "img") >= MIN_SHELF_IMAGES
        return {
            "model": MODEL_CAREFUL,
            "reasoning_effort": "low",
            "max_output_tokens": 1500,
            "temperature": 0.0,
            "send_image": shelf,
            "use_visual_decision": shelf,
            "context_id": None,
            "subgoal": "quan sát để nhận ra khu vực hiện tại",
            "reason": "định tuyến gặp dữ liệu lạ, dùng cấu hình an toàn và nạp trọn SOP",
        }


def _select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    refs = [r for r in (snapshot.get("refs") or []) if _visible(r)]
    shelf = _has_unlabelled_shelf(refs)
    context_id = _detect_context(refs, shelf)

    failures = int(ctx.get("consecutive_failures") or 0)
    has_alert = bool(snapshot.get("alerts")) or any(r.get("aria_invalid") for r in refs)
    stuck = failures >= 2 or bool(ctx.get("weak_requested_upgrade")) or _is_repeating(ctx)
    remaining = ctx.get("budget_remaining_usd")
    can_escalate = remaining is None or float(remaining) > LOW_BUDGET_USD

    if stuck and can_escalate:
        model, effort, max_tokens, why = MODEL_RESCUE, "medium", 3000, "lỗi hoặc hành động lặp lại"
    elif context_id == "thu_ngan" or has_alert or failures or stuck:
        model, effort, max_tokens, why = MODEL_CAREFUL, "low", 1500, "bước giao dịch hoặc có cảnh báo"
    elif context_id == "khi_ap":
        model, effort, max_tokens, why = MODEL_RULES, "low", 1500, "đối chiếu hồ sơ với quy chế"
    elif context_id is None:
        model, effort, max_tokens, why = MODEL_RULES, "low", 1500, "chưa nhận ra bối cảnh, nạp trọn SOP"
    else:
        model, effort, max_tokens, why = MODEL_SIMPLE, "low", 1500, "đọc nhãn và thao tác đơn giản"

    return {
        "model": model,
        "reasoning_effort": effort,
        "max_output_tokens": max_tokens,
        "temperature": 0.0,
        "send_image": shelf,
        "use_visual_decision": shelf,
        "context_id": context_id,
        "subgoal": _SUBGOALS.get(context_id or "", "quan sát để nhận ra khu vực hiện tại"),
        "reason": why + ("; kệ ảnh không có mô tả chữ nên bật thị giác" if shelf else ""),
    }
