"""Mô-đun [2] — Quan sát DOM & Cây WAI-ARIA thuần túy (`harness/agent/perception.py`, 0 phụ thuộc `memory`)."""
from __future__ import annotations

from typing import Any

from harness.runtime.agent_dom import aria_tree, collect_raw, wait_dom_settled
from harness.runtime.types import MAX_SNAPSHOT_CHARS, RefItem, Snapshot

# Ngưỡng opacity dưới mức này được xem là phần tử tàng hình (bẫy giao diện ẩn khỏi mắt người dùng)
INVISIBLE_OPACITY = 0.05


def observe_page(page: Any, seq: int) -> Snapshot:
    'Thu thập `Snapshot` DOM/WAI-ARIA sạch từ trình duyệt (tách biệt hoàn toàn khỏi Working Memory).'
    snap_id = f"s{seq}"

    # trước khi chốt bản chụp (tránh chụp lúc cụm điều khiển đang bận cập nhật DOM).
    wait_dom_settled(page)
    raw = collect_raw(page, snap_id)

    if raw.get("busy") or raw.get("pending_fetch"):
        wait_dom_settled(page)
        raw = collect_raw(page, snap_id)

    refs: list[RefItem] = []
    for it in raw["items"]:
        if float(it.get("opacity", 1.0)) < INVISIBLE_OPACITY:
            continue
        refs.append({
            "ref": it["ref"],
            "role": it["role"],
            "name": it["accessible_name"],
            "region": it["region"],
            "in_dialog": it["in_dialog"],
            "tag": it["tag"],
            "input_type": it["input_type"],
            "native_id": it["native_id"],
            "autocomplete": it["autocomplete"],
            "aria_invalid": it["aria_invalid"],
            "described_by": it["described_by"],
            "options": it["options"],
            "checked": it["checked"],
            "href": it["href"],
            "src": it["src"],
            "opacity": it["opacity"],
            "bbox": it["bbox"],
            "fingerprint": it["fingerprint"],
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
