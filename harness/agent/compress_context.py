"""Mô-đun [5] — Nén ngữ cảnh trước khi gọi model (`harness/agent/compress_context.py`).

Chỉ bỏ phần trùng lặp về hình thức: thụt lề JSON, trường rỗng, nhật ký thao tác cũ và dòng lặp liên tiếp.
Giữ nguyên lời ủy thác, dữ kiện, giả thuyết, cảnh báo, chữ trên trang và mọi `ref` hiện tại.
Khối nào không đọc được đúng định dạng thì để nguyên khối đó.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable, Mapping

from harness.runtime.types import Snapshot, StepContext

MAX_PROMPT_CHARS = 60_000
KEEP_TRIED_ACTIONS = 5
_CUT_NOTE = "\n[... đã cắt bớt phần giữa do quá dài ...]\n"
_REFS_HEAD = "\ninteractive_refs:\n"
_REFS_TAIL = "\n</current_snapshot>"


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _slim_progress(value: Any) -> Any:
    """Giữ phòng đã qua, sự kiện trang và vài thao tác gần nhất."""
    if not isinstance(value, dict):
        return value
    out = dict(value)
    tried = out.get("tried_actions_log")
    if isinstance(tried, list):
        keys = ("step", "action_type", "name", "region", "gate_verdict", "error_code", "detail")
        out["tried_actions_log"] = [
            {k: t[k] for k in keys if t.get(k) not in (None, "", "OK", "ALLOW")} if isinstance(t, dict) else t
            for t in tried[-KEEP_TRIED_ACTIONS:]
        ]
        if len(tried) > KEEP_TRIED_ACTIONS:
            out["older_actions_omitted"] = len(tried) - KEEP_TRIED_ACTIONS
    return out


def _rewrite_json_block(prompt: str, tag: str, transform: Callable[[Any], Any] | None = None) -> str:
    """Viết gọn phần JSON trong `<tag>`; dòng chữ đứng trước JSON (nếu có) được giữ nguyên."""
    m = re.search(rf"<{tag}>\n(.*?)\n</{tag}>", prompt, re.DOTALL)
    if m is None:
        return prompt
    body = m.group(1)
    start = re.search(r"^[\[{]", body, re.MULTILINE)
    if start is None:
        return prompt
    try:
        value = json.loads(body[start.start():])
    except ValueError:
        return prompt
    new_body = body[:start.start()] + _dumps(transform(value) if transform else value)
    return prompt[:m.start(1)] + new_body + prompt[m.end(1):]


def _compact_refs(prompt: str) -> str:
    """Mỗi phần tử một dòng, bỏ trường rỗng; không bỏ phần tử nào."""
    head = prompt.rfind(_REFS_HEAD)
    tail = prompt.rfind(_REFS_TAIL)
    if head < 0 or tail < head:
        return prompt
    start = head + len(_REFS_HEAD)
    try:
        refs = json.loads(prompt[start:tail])
    except ValueError:
        return prompt
    if not isinstance(refs, list) or not all(isinstance(r, dict) for r in refs):
        return prompt
    lines = [_dumps({k: v for k, v in r.items() if v not in (None, "", [])}) for r in refs]
    return prompt[:start] + "\n".join(lines) + prompt[tail:]


def _fold_lines(prompt: str) -> str:
    """Bỏ khoảng trắng cuối dòng, gộp dòng trống và các dòng lịch sử giống hệt nhau liên tiếp."""
    out: list[str] = []
    repeat = 1
    for raw in prompt.split("\n"):
        line = raw.rstrip()
        if out and line == out[-1]:
            if not line:
                continue
            if line.startswith(("✓", "✗", "🛡")):
                repeat += 1
                continue
        if repeat > 1:
            out[-1] += f" (×{repeat})"
            repeat = 1
        out.append(line)
    if repeat > 1:
        out[-1] += f" (×{repeat})"
    return "\n".join(out)


def compress_context(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    default_prompt: str,
) -> str:
    """Trả prompt đã nén, luôn khác rỗng và không quá 60.000 ký tự."""
    _ = (snapshot, route, ctx)
    out = _compact_refs(default_prompt)
    out = _rewrite_json_block(out, "delegation")
    out = _rewrite_json_block(out, "progress_log", _slim_progress)
    for tag in ("verified_facts", "unverified_hypotheses", "route_and_tools"):
        out = _rewrite_json_block(out, tag)
    out = _fold_lines(out)
    if not out.strip():
        return default_prompt
    if len(out) > MAX_PROMPT_CHARS:
        # Đầu prompt chứa ủy thác và dữ kiện, cuối prompt chứa các ref hiện tại: cắt phần giữa.
        room = MAX_PROMPT_CHARS - len(_CUT_NOTE)
        head = room // 2
        out = out[:head] + _CUT_NOTE + out[-(room - head):]
    return out
