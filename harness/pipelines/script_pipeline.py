"""Mô-đun [1] — Kịch bản Playwright thuần $0 cho Tiền Sảnh & cờ chuyển quyền sang Agent (`harness/pipelines/script_pipeline.py`)."""
from __future__ import annotations

from typing import Any, Mapping


def run_script_pipeline(page: Any, credentials: Mapping[str, Any]) -> dict[str, Any]:
    """Submit the visible fixed form, or delegate a changed form to the agent."""
    try:
        kiosk_btn = page.get_by_role("button", name="Trạm kiểm thẻ thành viên", exact=True)
        if kiosk_btn.count() == 1:
            kiosk_btn.click(timeout=2000)

        required_selectors = ("#member-id", "#member-password", "#booking-ref", "#btn-checkin-submit")

        if any((page.locator(sel).count() != 1 or not page.locator(sel).is_visible()) for sel in required_selectors):
            return {
                "ok": False,
                "passed": False,
                "error_code": "NOT_FOUND",
                "fallback_to_agent": True,
                "detail": f"Selector cứng không khớp ({required_selectors}) → chuyển sang vòng lặp Agent.",
            }

        page.fill("#member-id", str(credentials["member_id"]))
        page.fill("#member-password", str(credentials["password"]))
        page.fill("#booking-ref", str(credentials["booking_code"]))
        page.click("#btn-checkin-submit")
        return {
            "ok": True,
            "passed": True,
            "error_code": "OK",
            "fallback_to_agent": True,
            "detail": "Đã gửi biểu mẫu Tiền Sảnh bằng script $0.",
        }
    except Exception as exc:
        return {"ok": False, "passed": False, "error_code": "EXEC_ERROR",
                "fallback_to_agent": True,
                "detail": "Quan sát lại biểu mẫu sau lỗi " + type(exc).__name__}
