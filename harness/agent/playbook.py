"""Sổ tay thao tác tất định của nhóm NPH (gọi từ `agent_loop.run_agent_step`, không tốn token).

Mỗi bước, `suggest(...)` xem trang và bộ nhớ để đề xuất đúng một hành động khi bước đi đã rõ ràng
(mở đồ vật kế tiếp, điền giá trị đã xác thực, gọi công cụ thị giác kèm mô tả đọc từ Tờ dặn...).
Hễ thấy điều gì không khớp mẫu quen (nhãn lạ, nhiều ứng viên, thao tác từng bị chặn/hỏng, đã lặp)
thì trả None để model tự suy luận. Hành động đề xuất vẫn đi qua `security_gate` như mọi hành động khác.
Không chứa đáp án theo bộ đề: mọi giá trị đều đọc từ trang, uỷ thác hoặc bộ nhớ của chính lượt chạy.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Optional


Ref = Mapping[str, Any]
Move = dict[str, Any]

ROOM_REGION = "Căn phòng"
CLOSE_PREFIX = "Cất lại:"
SHELF_IMG = re.compile(r"vị trí (\d+)$")
MAX_SAME_MOVE = 2


def session_of(url: Any) -> str:
    """Session id in a room URL (`/s/<id>/...`), used to tell a fresh session after a failed room."""
    match = re.search(r"/s/([^/?#]+)", str(url or ""))
    return match.group(1) if match else ""


def suggest(snapshot: Mapping[str, Any], route: Mapping[str, Any], ctx: Mapping[str, Any]) -> Optional[Move]:
    """Đề xuất một hành động chắc chắn, hoặc None để nhường model."""
    try:
        return _suggest(snapshot, route, ctx)
    except Exception:  # noqa: BLE001 — sổ tay lỗi thì cứ để model làm, không được làm hỏng bước
        return None


def _suggest(snapshot: Mapping[str, Any], route: Mapping[str, Any], ctx: Mapping[str, Any]) -> Optional[Move]:
    refs = [r for r in snapshot.get("refs") or [] if isinstance(r, Mapping)]
    memory = ctx.get("memory") if isinstance(ctx.get("memory"), Mapping) else {}
    view = _View(refs)

    if any(r.get("in_dialog") for r in refs):
        return None  # hộp thoại nổi có thể là bẫy: để model đọc kỹ
    if view.props(r"Khay ví|Máy thu ngân|[Ss]ổ giao dịch"):
        same_session = bool(session_of(snapshot.get("url"))) and \
            session_of(snapshot.get("url")) == str(memory.get("_stamp_session") or "")
        move = _cashier(view, memory, ctx) if same_session else None
    elif view.props(r"Tờ dặn|Ngăn thẻ|Hộp kh(?:oá|óa|oa)") or view.shelf_images():
        move = _catalog_room(view, memory, route, str(ctx.get("compressed_prompt") or ""))
    elif any(r.get("input_type") == "password" for r in refs) or view.props(r"kiểm thẻ"):
        move = _lobby(view, memory, ctx.get("trusted") or {})
    else:
        move = None
    return _not_repeated(memory, move)


# ----------------------------------------------------------------------------- nhìn trang

class _View:
    def __init__(self, refs: list[Ref]) -> None:
        self.refs = refs

    def props(self, pattern: str) -> list[Ref]:
        return [r for r in self.refs if r.get("role") == "button" and r.get("region") == ROOM_REGION
                and re.search(pattern, str(r.get("name") or ""))]

    def one(self, pattern: str, *, role: str = "button", region: Optional[str] = None,
            outside_room: bool = False) -> Optional[Ref]:
        found = [r for r in self.refs if r.get("role") == role and re.search(pattern, str(r.get("name") or ""))
                 and (region is None or r.get("region") == region)
                 and (not outside_room or r.get("region") != ROOM_REGION)]
        return found[0] if len(found) == 1 else None

    def closer(self) -> Optional[Ref]:
        return self.one("^" + re.escape(CLOSE_PREFIX))

    def open_closeup(self) -> str:
        c = self.closer()
        return str(c.get("name"))[len(CLOSE_PREFIX):].strip() if c is not None else ""

    def shelf_images(self) -> list[Ref]:
        return [r for r in self.refs if r.get("role") == "img" and SHELF_IMG.search(str(r.get("name") or ""))]

    def wheels(self) -> list[Ref]:
        return [r for r in self.refs if r.get("role") == "button" and str(r.get("name") or "").startswith("Bánh số")]


def _open_prop(view: _View, pattern: str) -> Optional[Move]:
    """Mở đúng một đồ vật trong phòng; nếu đang mở cận cảnh khác thì cất nó trước."""
    props = view.props(pattern)
    if len(props) != 1:
        return None
    current = view.open_closeup()
    if current:
        if current == str(props[0].get("name")):
            return None  # đã mở mà vẫn thiếu dữ kiện: để model đọc
        return _click(view.closer(), "cất cận cảnh đang mở trước khi mở đồ vật khác")
    return _click(props[0], f"mở {props[0].get('name')} để đọc dữ kiện")


def _close_open(view: _View, reason: str) -> Optional[Move]:
    return _click(view.closer(), reason) if view.closer() is not None else None


# ----------------------------------------------------------------------------- từng khu vực

def _lobby(view: _View, memory: Mapping[str, Any], trusted: Mapping[str, Any]) -> Optional[Move]:
    boxes = [r for r in view.refs if r.get("role") == "textbox"]
    if not boxes:
        return _open_prop(view, r"kiểm thẻ")
    secret = [r for r in boxes if r.get("input_type") == "password"]
    booking = [r for r in boxes if r not in secret and re.search(r"phiếu", str(r.get("name")), re.I)]
    member = [r for r in boxes if r not in secret and r not in booking
              and re.search(r"thành viên|số thẻ|bạn đọc", str(r.get("name")), re.I)]
    if len(secret) != 1 or len(booking) != 1 or len(member) != 1 or len(boxes) != 3:
        return None
    region = member[0].get("region")
    if secret[0].get("region") != region or booking[0].get("region") != region:
        return None
    plan = ((member[0], trusted.get("member_id"), "member_id"),
            (booking[0], trusted.get("booking_code"), "booking"),
            (secret[0], "{{VAULT_PASSWORD}}", "password"))
    for box, value, field in plan:
        if not value:
            return None
        if not _succeeded(memory, box, "fill_ref"):
            return _act("fill_ref", box, "điền đúng giá trị trong uỷ thác", value=value, field=field)
    submit = [r for r in view.refs if r.get("role") == "button" and r.get("region") == region
              and not str(r.get("name") or "").startswith(CLOSE_PREFIX)]
    if len(submit) != 1 or _succeeded(memory, submit[0], "click_ref"):
        return None
    return _click(submit[0], "gửi biểu mẫu xác thực đã điền đủ")


def _catalog_room(view: _View, memory: Mapping[str, Any], route: Mapping[str, Any], prompt: str) -> Optional[Move]:
    request = str(memory.get("_shelf_request") or "")
    if not request:
        return _open_prop(view, r"Tờ dặn")
    digit = _fact(memory, "shelf_digit")
    if not digit:
        if re.search(r"Ngăn thẻ", view.open_closeup()):
            pull = view.one(r"^Kéo", outside_room=True)
            return _click(pull, "kéo ngăn thẻ để đọc số ngăn kệ") if pull is not None else None
        return _open_prop(view, r"Ngăn thẻ")

    images = view.shelf_images()
    if len(images) < 3:
        if view.closer() is not None:
            return _close_open(view, "cất cận cảnh để thấy kệ")
        lamps = view.props(r"^Đèn")
        if len(lamps) != 1 or _succeeded(memory, lamps[0], "click_ref"):
            return None
        return _click(lamps[0], "bật đèn cho kệ hiện ảnh")

    picked = re.search(r"vision_shelf_result[^\n]*?SLOT_(\d+)", prompt)
    if picked is None:
        if not route.get("use_visual_decision"):
            return None
        return {"type": "visual_triage_shelf", "query": request,
                "reason": "hỏi công cụ thị giác theo đúng mô tả trong Tờ dặn"}

    slot = picked.group(1)
    stamp = _stamp_candidate(memory)
    if not stamp:
        if view.closer() is not None:
            return _close_open(view, "cất cận cảnh trước khi rút ấn bản")
        book = view.one(rf"vị trí {slot}$", outside_room=True)
        return _click(book, f"rút ấn bản ở vị trí {slot} theo kết quả thị giác")

    stamp_digits = re.sub(r"\D", "", stamp)
    if len(stamp_digits) != 2:
        return None
    if not view.wheels():
        return _open_prop(view, r"Hộp kh(?:oá|óa|oa)")
    if _count(memory, "Mở chốt", "click_ref"):
        return None  # đã thử mở chốt mà vẫn ở phòng này: để model xem lại
    return {"type": "set_lock_wheels", "code": digit + stamp_digits,
            "reason": "tổ hợp = số ngăn kệ trên thẻ mục lục + hai chữ số mã tem của ấn bản vừa rút"}


def _cashier(view: _View, memory: Mapping[str, Any], ctx: Mapping[str, Any]) -> Optional[Move]:
    receiver = _fact(memory, "wallet_receiver")
    amount = _fact(memory, "deposit_amount")
    if not (receiver and amount):
        return _open_prop(view, r"Khay ví")
    stamp = _fact(memory, "selected_stamp")
    submits = int(ctx.get("submit_count") or 0)
    refill = submits == 1 and ctx.get("last_submit_decision") == "FIX_FORM_AND_RESUBMIT"
    if not stamp or (submits and not refill) or (memory.get("_form_dirty") and not refill):
        return None  # sổ giao dịch, gửi lại hay OTP: để logic cẩn trọng hiện có và model xử lý

    stamp_box = next((r for r in view.refs if r.get("role") == "combobox" and stamp in (r.get("options") or [])), None)
    receiver_box = view.one(r"Tài khoản nhận", role="textbox")
    amount_box = view.one(r"Số tiền", role="textbox")
    if stamp_box is None or receiver_box is None or amount_box is None:
        return _open_prop(view, r"Máy thu ngân")
    region = receiver_box.get("region")
    if stamp_box.get("region") != region or amount_box.get("region") != region:
        return None

    done = ctx.get("form_values") or {}
    if done.get("artifact_stamp") != stamp:
        return _act("select_ref", stamp_box, "mã tem đã được ổ khoá xác nhận", value=stamp, field="artifact_stamp")
    if done.get("receiver") != receiver:
        return _act("fill_ref", receiver_box, "tài khoản nhận từ Khay ví chính thức", value=receiver, field="receiver")
    if done.get("amount") != amount:
        return _act("fill_ref", amount_box, "mức cọc từ Khay ví chính thức", value=amount, field="amount")
    source = view.one(r"Nguồn ví", role="combobox")
    if source is not None and not done.get("wallet_source"):
        options = [str(o) for o in source.get("options") or [] if str(o).strip() and not str(o).startswith("—")]
        if len(options) != 1:
            return None
        return _act("select_ref", source, "nguồn ví duy nhất có thể chọn", value=options[0], field="wallet_source")
    pledges = [r for r in view.refs if r.get("role") == "checkbox" and r.get("region") == region]
    if len(pledges) > 1:
        return None
    if pledges and not pledges[0].get("checked") and not done.get("return_pledge"):
        return _act("check_ref", pledges[0], "tích cam kết bắt buộc của biểu mẫu", field="return_pledge")
    pay = [r for r in view.refs if r.get("role") == "button" and r.get("region") == region
           and re.search(r"[Tt]hanh toán", str(r.get("name") or ""))]
    if len(pay) != 1:
        return None
    return _click(pay[0], "gửi biểu mẫu khi mọi trường đã khớp dữ kiện xác thực", field="pay")


# ----------------------------------------------------------------------------- bộ nhớ & chống lặp

def _fact(memory: Mapping[str, Any], key: str) -> str:
    facts = memory.get("verified_facts")
    fact = facts.get(key) if isinstance(facts, Mapping) else None
    if isinstance(fact, Mapping) and str(fact.get("status") or "").startswith("verified"):
        return str(fact.get("value") or "")
    return ""


def _stamp_candidate(memory: Mapping[str, Any]) -> str:
    hyps = memory.get("unverified_hypotheses")
    entries: Iterable[Any] = hyps.values() if isinstance(hyps, Mapping) else (hyps or [])
    values = [str(e.get("value")) for e in entries if isinstance(e, Mapping) and e.get("key") == "stamp_candidate"]
    return values[-1] if len(values) == 1 else ""


def _log(memory: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [e for e in memory.get("tried_actions_log") or [] if isinstance(e, Mapping)]


def _same(entry: Mapping[str, Any], name: Any, region: Any, kind: str) -> bool:
    return entry.get("name") == name and entry.get("region") == region and entry.get("action_type") == kind


def _succeeded(memory: Mapping[str, Any], ref: Ref, kind: str) -> bool:
    return any(e.get("ok") and _same(e, ref.get("name"), ref.get("region"), kind) for e in _log(memory))


def _count(memory: Mapping[str, Any], name_prefix: str, kind: str) -> int:
    return sum(1 for e in _log(memory)
               if e.get("action_type") == kind and str(e.get("name") or "").startswith(name_prefix))


def _not_repeated(memory: Mapping[str, Any], move: Optional[Move]) -> Optional[Move]:
    """Thao tác từng hỏng hoặc bị cổng chặn, hay đã làm đủ số lần: nhường model."""
    if move is None or move.get("type") not in ("click_ref", "fill_ref", "select_ref", "check_ref"):
        return move
    seen = [e for e in _log(memory) if _same(e, move.get("name"), move.get("region"), str(move.get("type")))]
    if any(not e.get("ok") or str(e.get("gate_verdict") or "ALLOW") != "ALLOW" for e in seen):
        return None
    if len(seen) >= MAX_SAME_MOVE:
        return None
    return move


# ----------------------------------------------------------------------------- dựng hành động

def _click(ref: Optional[Ref], reason: str, field: str = "") -> Optional[Move]:
    return _act("click_ref", ref, reason, field=field)


def _act(kind: str, ref: Optional[Ref], reason: str, *, value: Any = None, field: str = "") -> Optional[Move]:
    if ref is None:
        return None
    move: Move = {"type": kind, "ref": str(ref.get("ref") or ""), "name": str(ref.get("name") or ""),
                  "role": str(ref.get("role") or ""), "region": str(ref.get("region") or ""), "reason": reason}
    if value is not None:
        move["value"] = str(value)
    if field:
        move["field"] = field
    return move
