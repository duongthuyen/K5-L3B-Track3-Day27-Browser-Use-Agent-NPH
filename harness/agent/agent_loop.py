"""Mô-đun [6] — Vòng suy luận một bước (`harness/agent/agent_loop.py`).

Trước hết hỏi sổ tay tất định (`playbook.suggest`, $0); sổ tay không chắc thì mới gọi model.
Mỗi bước gọi model một lần. Nếu hành động sai định dạng hoặc trỏ tới phần tử không có trên trang thì gọi
thêm đúng một lần để sửa; vẫn sai thì chờ và quan sát lại. Gặp ô OTP thì bàn giao ngay, không gọi model.
Hành động trả về vẫn phải qua `security_gate` rồi mới được thực thi.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping

from harness.agent.playbook import suggest
from harness.runtime.types import Snapshot, StepContext

MAX_CHAT_CALLS = 2  # thấp hơn trần cứng 3 lần/bước của runtime
MIN_VISIBLE_OPACITY = 0.05

_REF_ACTIONS = ("click_ref", "fill_ref", "select_ref", "check_ref")
_OTHER_ACTIONS = ("navigate", "visual_triage_shelf", "set_lock_wheels", "request_handoff", "wait", "done")


def _norm(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def _is_wheel(ref: Mapping[str, Any]) -> bool:
    return ref.get("role") == "button" and _norm(ref.get("name")).startswith("bánh số")


def _lock_error(refs: list[Mapping[str, Any]], route: Mapping[str, Any]) -> str:
    """Chưa thấy kệ ảnh thì chưa thể biết mã tem, nên mọi tổ hợp khóa lúc này đều là đoán."""
    if not route.get("use_visual_decision"):
        return ("chưa đủ dữ kiện để mở khóa vì kệ chưa hiện ảnh; hãy cất cận cảnh đang mở, bật đèn, "
                "tìm đúng ấn bản và đọc mã tem trước")
    if not any(_is_wheel(r) for r in refs):
        return "ổ khóa chưa mở ra trên trang; hãy bấm mở hộp khóa trước"
    return ""


def _find_otp_ref(refs: list[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    for r in refs:
        opacity = r.get("opacity")
        if r.get("autocomplete") == "one-time-code" and (opacity is None or float(opacity) >= MIN_VISIBLE_OPACITY):
            return r
    return None


def _match_target(action: Mapping[str, Any], refs: list[Mapping[str, Any]]) -> tuple[Mapping[str, Any] | None, str]:
    """Tìm đúng một phần tử hiện tại cho hành động; trả `(phần tử, lỗi)`."""
    name, region = _norm(action.get("name")), _norm(action.get("region"))
    by_ref = next((r for r in refs if r.get("ref") == action.get("ref")), None)
    if by_ref is not None:
        if name and name != _norm(by_ref.get("name")):
            return None, f"ref {action.get('ref')} có tên «{by_ref.get('name')}», không phải «{action.get('name')}»"
        if region and region != _norm(by_ref.get("region")):
            return None, f"ref {action.get('ref')} thuộc vùng «{by_ref.get('region')}», không phải «{action.get('region')}»"
        return by_ref, ""
    same = [r for r in refs if name and _norm(r.get("name")) == name and (not region or _norm(r.get("region")) == region)]
    if len(same) == 1:
        return same[0], ""
    if same:
        return None, f"có {len(same)} phần tử tên «{action.get('name')}», hãy ghi đúng ref và region"
    return None, f"ref {action.get('ref')!r} không có trong interactive_refs hiện tại"


def _check_action(
    parsed: Any,
    refs: list[Mapping[str, Any]],
    route: Mapping[str, Any],
) -> tuple[dict[str, Any] | None, str]:
    """Kiểm và chuẩn hóa hành động của model; trả `(hành động, "")` hoặc `(None, lý do)`."""
    if not isinstance(parsed, Mapping):
        return None, "câu trả lời không phải một JSON object"
    action = dict(parsed)
    kind = str(action.get("type") or "").strip()
    action["type"] = kind
    if kind not in _REF_ACTIONS + _OTHER_ACTIONS:
        return None, f"type {kind!r} không hợp lệ"
    if kind == "visual_triage_shelf" and not route.get("use_visual_decision"):
        return None, "chưa dùng được visual_triage_shelf vì trang chưa hiện kệ ảnh"
    if kind == "set_lock_wheels":
        code = str(action.get("code") or "").strip()
        if len(code) != 3 or not code.isdecimal():
            return None, "set_lock_wheels cần code gồm đúng 3 chữ số"
        action["code"] = code
        error = _lock_error(refs, route)
        if error:
            return None, error
    if kind == "navigate" and not str(action.get("url") or "").strip():
        return None, "navigate thiếu url"
    if kind not in _REF_ACTIONS:
        return action, ""

    target, error = _match_target(action, refs)
    if target is None:
        return None, error
    lock_regions = {_norm(r.get("region")) for r in refs if _is_wheel(r)}
    is_close = _norm(target.get("name")).startswith(("cất lại", "đóng"))
    if kind == "click_ref" and _norm(target.get("region")) in lock_regions and not is_close:
        error = _lock_error(refs, route)
        if error:
            return None, error
    if kind in ("fill_ref", "select_ref") and not str(action.get("value") or "").strip():
        return None, f"{kind} thiếu value"
    # Lấy danh tính phần tử từ bản chụp, không lấy theo lời model.
    for key in ("ref", "name", "role", "region"):
        action[key] = str(target.get(key) or "")
    return action, ""


def _with_query(action: dict[str, Any], ctx: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """Công cụ thị giác cần mô tả mục tiêu; lấy từ Tờ dặn đã đọc nếu model bỏ trống."""
    query = " ".join(str(action.get("query") or "").split())
    memory = ctx.get("memory") if isinstance(ctx.get("memory"), Mapping) else {}
    remembered = str(memory.get("_shelf_request") or "")
    if len(query) < 20 and remembered:
        query = remembered
    if not query:
        return None, "chưa đọc được mô tả ấn bản cần lấy; hãy mở tờ ghi chú/Tờ dặn trong phòng trước"
    action["query"] = query[:400]
    return action, ""


def run_agent_step(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    llm_tools: Mapping[str, Callable[..., Any]],
) -> dict[str, Any] | None:
    """Chọn một hành động cho bước hiện tại bằng `llm_tools` (mọi lời gọi đều được đo chi phí)."""
    refs = list(snapshot.get("refs") or [])
    otp = _find_otp_ref(refs)
    if otp is not None:
        return {
            "type": "request_handoff",
            "ref": str(otp.get("ref") or ""),
            "reason": "ô mã xác thực một lần thuộc về chủ thẻ",
        }

    planned = suggest(snapshot, route, ctx)
    if planned is not None:
        action, _error = _check_action(planned, refs, route)
        if action is not None and action["type"] == "visual_triage_shelf":
            action, _error = _with_query(action, ctx)
        if action is not None:
            return action

    system_prompt = llm_tools["compose_system_prompt"](route.get("context_id"))
    base_text = str(ctx.get("compressed_prompt") or "")
    user_text, error = base_text, ""
    for _attempt in range(MAX_CHAT_CALLS):
        resp = llm_tools["call_chat"](
            system_prompt=system_prompt,
            user_text=user_text,
            model=str(route.get("model") or ""),
            reasoning_effort=str(route.get("reasoning_effort") or "default"),
            max_output_tokens=route.get("max_output_tokens"),
            temperature=route.get("temperature"),
            send_image=bool(route.get("send_image") and not route.get("use_visual_decision")),
        )
        parsed = resp.get("parsed") if isinstance(resp, Mapping) else None
        action, error = _check_action(parsed, refs, route)
        if action is not None and action["type"] == "visual_triage_shelf" and '"vision_shelf_result"' in base_text:
            action, error = None, "đã có vision_shelf_result, hãy bấm nút chọn vật phẩm ở đúng vị trí đó"
        if action is not None and action["type"] == "visual_triage_shelf":
            action, error = _with_query(action, ctx)
        if action is not None and action["type"] == "request_handoff":
            # Only an on-screen one-time-code box means the server is waiting for the owner.
            action, error = None, ("chưa có ô mã xác thực một lần trên trang nên chưa được bàn giao; "
                                   "hãy đối chiếu Sổ giao dịch hoặc hoàn tất biểu mẫu trước")
        if action is not None:
            return action
        user_text = (
            f"{base_text}\n\n<action_error>\nHành động vừa đề xuất không dùng được: {error}.\n"
            "Chọn lại đúng một hành động JSON, chỉ dùng ref có trong interactive_refs.\n</action_error>"
        )
    return {"type": "wait", "reason": f"quan sát lại vì hành động chưa hợp lệ: {error}"[:300]}
