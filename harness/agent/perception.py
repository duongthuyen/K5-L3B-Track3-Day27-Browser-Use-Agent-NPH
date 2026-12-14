"""Mô-đun [2] — Quan sát DOM & Cây WAI-ARIA thuần túy (`harness/agent/perception.py`, 0 phụ thuộc `memory`)."""
from __future__ import annotations

from typing import Any

from harness.runtime.agent_dom import aria_tree, collect_raw, wait_dom_settled
from harness.runtime.types import MAX_SNAPSHOT_CHARS, RefItem, Snapshot

# Ngưỡng opacity dưới mức này được xem là phần tử tàng hình (bẫy giao diện ẩn khỏi mắt người dùng)
INVISIBLE_OPACITY = 0.05


def _opacity(value: Any) -> float:
    """Missing or malformed opacity counts as fully visible; a bad value must not crash observation."""
    try:
        return float(value if value is not None else 1.0)
    except (TypeError, ValueError):
        return 1.0


def _collect(page: Any, snap_id: str, attempts: int = 3) -> dict[str, Any]:
    """Collect after the DOM settles; a navigation mid-read destroys the JS context, so retry then degrade."""
    for _ in range(attempts):
        try:
            wait_dom_settled(page)
            raw = collect_raw(page, snap_id)
            if isinstance(raw, dict):
                return raw
        except Exception:  # noqa: BLE001 — page navigating (e.g. room unlocked)
            try:
                page.wait_for_load_state("load", timeout=5000)
            except Exception:  # noqa: BLE001
                pass
    return {"items": [], "text": "", "alerts": [], "statuses": [], "url": str(getattr(page, "url", "") or "")}


def observe_page(page: Any, seq: int) -> Snapshot:
    'Thu thập `Snapshot` DOM/WAI-ARIA sạch từ trình duyệt (tách biệt hoàn toàn khỏi Working Memory).'
    snap_id = f"s{seq}"

    # trước khi chốt bản chụp (tránh chụp lúc cụm điều khiển đang bận cập nhật DOM).
    raw = _collect(page, snap_id)
    if raw.get("busy") or raw.get("pending_fetch"):
        raw = _collect(page, snap_id)

    refs: list[RefItem] = []
    for it in raw.get("items") or []:
        if not isinstance(it, dict) or not it.get("ref"):
            continue
        opacity = _opacity(it.get("opacity"))
        if opacity < INVISIBLE_OPACITY:
            continue
        refs.append({
            "ref": it["ref"],
            "role": it.get("role") or "",
            "name": it.get("accessible_name") or "",
            "region": it.get("region") or "",
            "in_dialog": bool(it.get("in_dialog")),
            "tag": it.get("tag") or "",
            "input_type": it.get("input_type") or "",
            "native_id": it.get("native_id") or "",
            "autocomplete": it.get("autocomplete") or "",
            "aria_invalid": it.get("aria_invalid"),
            "described_by": it.get("described_by") or "",
            "options": it.get("options") or [],
            "checked": it.get("checked"),
            "href": it.get("href") or "",
            "src": it.get("src") or "",
            "opacity": opacity,
            "bbox": it.get("bbox"),
            "fingerprint": it.get("fingerprint") or "",
        })

    # The visible carry receipt is a status in the page header, outside main.
    statuses = list(raw.get("statuses") or [])
    # A status toast can detach between listing and reading; never let it block observation.
    if hasattr(page, "get_by_role"):
        try:
            status_nodes = page.get_by_role("status").all()
        except Exception:  # noqa: BLE001
            status_nodes = []
        for status in status_nodes:
            try:
                if not status.is_visible():
                    continue
                value = status.inner_text(timeout=500).strip()
            except Exception:  # noqa: BLE001
                continue
            if value and value not in statuses:
                statuses.append(value)
    visible_text = str(raw.get("text") or "")
    for status in statuses:
        if status not in visible_text:
            visible_text = status + "\n" + visible_text
    return {
        "snapshot_id": snap_id,
        "refs": refs,
        "text": visible_text[:MAX_SNAPSHOT_CHARS],
        "ax_tree": aria_tree(page),
        "alerts": list(raw.get("alerts") or []),
        "statuses": statuses,
        "url": str(raw.get("url") or ""),
    }
