from __future__ import annotations

import json
import queue
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from app.config import BROWSER_PROFILE_DIR, SCREENSHOTS_DIR, settings
from app.schemas.application import FormFieldEntry
from app.schemas.profile import MasterProfileData
from app.services.browser.adapters.ashby import AshbyAdapter
from app.services.browser.adapters.base import FormAdapter
from app.services.browser.adapters.generic import GenericAdapter
from app.services.browser.adapters.greenhouse import GreenhouseAdapter
from app.services.browser.adapters.lever import LeverAdapter
from app.services.browser.captcha_detector import detect_human_gate


def get_adapter(ats_type: str) -> FormAdapter:
    ats = (ats_type or "").lower()
    if ats == "greenhouse":
        return GreenhouseAdapter()
    if ats == "lever":
        return LeverAdapter()
    if ats == "ashby":
        return AshbyAdapter()
    return GenericAdapter()


@dataclass
class LiveDraftSession:
    draft_id: int
    page: Any
    target_frame: Any
    adapter_name: str
    submit_selectors: list[str]
    expires_at: datetime


def _find_form_frame(page, max_wait_sec: int = 12):
    """
    Waits up to max_wait_sec for hosted or EMBEDDED ATS forms (e.g., Greenhouse
    iframe embedded inside databricks.com, stripe.com, rubrik.com, etc.).
    Returns the Playwright Frame (or Page) containing the actual application form.
    """
    form_probes = (
        "#first_name",
        "#preferred_name",
        "#email",
        "input[name='name']",
        "input[name='_systemfield_name']",
        "input[type='email']",
    )
    for _ in range(max_wait_sec):
        # Prioritize embedded ATS iframes first
        frames = list(page.frames)
        prioritized = sorted(
            frames,
            key=lambda f: 0
            if any(k in (f.url or "").lower() for k in ("greenhouse.io/embed", "job-boards.greenhouse", "lever.co", "ashbyhq.com"))
            else 1,
        )
        for frame in prioritized:
            for sel in form_probes:
                try:
                    loc = frame.locator(sel)
                    if loc.count() > 0 and loc.first.is_visible(timeout=250):
                        return frame
                except Exception:
                    continue
        time.sleep(1.0)
    return page


class PlaywrightWorker:
    """
    Runs sync Playwright inside a single dedicated background thread.
    This avoids Windows Python 3.13 asyncio event-loop conflicts with FastAPI.
    """

    def __init__(self) -> None:
        self._tasks: queue.Queue[tuple[Callable[[], Any], Future]] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._playwright = None
        self._context = None
        self._sessions: dict[int, LiveDraftSession] = {}

    def _ensure_started(self) -> None:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run_loop, name="playwright-worker", daemon=True)
                self._thread.start()

    def _ensure_browser(self):
        from playwright.sync_api import sync_playwright

        if self._playwright is None:
            self._playwright = sync_playwright().start()
        if self._context is None:
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(BROWSER_PROFILE_DIR),
                headless=settings.PLAYWRIGHT_HEADLESS,
                viewport={"width": 1280, "height": 900},
                args=["--disable-blink-features=AutomationControlled"],
            )
        return self._context

    def _cleanup_expired(self) -> None:
        now = datetime.now(timezone.utc)
        expired = [did for did, s in self._sessions.items() if s.expires_at < now]
        for did in expired:
            sess = self._sessions.pop(did, None)
            if sess:
                try:
                    sess.page.close()
                except Exception:
                    pass

    def _run_loop(self) -> None:
        while True:
            try:
                fn, fut = self._tasks.get(timeout=5.0)
            except queue.Empty:
                self._cleanup_expired()
                continue
            try:
                result = fn()
                fut.set_result(result)
            except Exception as exc:
                fut.set_exception(exc)

    def submit_call(self, fn: Callable[[], Any], timeout: float = 90.0) -> Any:
        self._ensure_started()
        fut: Future = Future()
        self._tasks.put((fn, fut))
        return fut.result(timeout=timeout)

    def prepare_draft(
        self,
        draft_id: int,
        url: str,
        ats_type: str,
        profile: MasterProfileData,
        resume_pdf_path: Path | None,
    ) -> dict:
        def _do():
            ctx = self._ensure_browser()
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=40000)

            # Wait for hosted or embedded ATS iframe (e.g. Databricks / Stripe Greenhouse embed)
            target_frame = _find_form_frame(page, max_wait_sec=12)

            preview_path = SCREENSHOTS_DIR / f"draft_{draft_id}_preview.png"
            needs_human, reason = detect_human_gate(target_frame)
            if not needs_human and target_frame is not page:
                # Only treat top-level gate as blocking if CAPTCHA widget appears on parent
                needs_human, reason = detect_human_gate(page)
            if needs_human:
                page.screenshot(path=str(preview_path), full_page=True)
                self._sessions[draft_id] = LiveDraftSession(
                    draft_id=draft_id,
                    page=page,
                    target_frame=target_frame,
                    adapter_name=get_adapter(ats_type).name,
                    submit_selectors=get_adapter(ats_type).submit_selectors,
                    expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.DRAFT_SESSION_TTL_MINUTES),
                )
                return {
                    "status": "needs_manual_action",
                    "error": reason,
                    "fields": [],
                    "uncertain": [],
                    "screenshot_path": str(preview_path),
                    "screenshot_name": preview_path.name,
                    "expires_at": self._sessions[draft_id].expires_at,
                }

            adapter = get_adapter(ats_type)
            fields = adapter.fill_without_submit(target_frame, profile, resume_pdf_path)
            time.sleep(0.5)

            # Scroll filled form into view before capturing review screenshot
            try:
                fn_loc = target_frame.locator("#first_name, input[name='name'], input[name='_systemfield_name']")
                if fn_loc.count() > 0:
                    fn_loc.first.scroll_into_view_if_needed(timeout=1500)
                else:
                    page.evaluate("window.scrollTo(0, 0)")
            except Exception:
                pass
            page.screenshot(path=str(preview_path), full_page=True)

            expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.DRAFT_SESSION_TTL_MINUTES)
            self._sessions[draft_id] = LiveDraftSession(
                draft_id=draft_id,
                page=page,
                target_frame=target_frame,
                adapter_name=adapter.name,
                submit_selectors=adapter.submit_selectors,
                expires_at=expires_at,
            )

            uncertain = [f for f in fields if f.is_uncertain]
            return {
                "status": "awaiting_approval",
                "error": "",
                "fields": [f.model_dump() for f in fields],
                "uncertain": [f.model_dump() for f in uncertain],
                "screenshot_path": str(preview_path),
                "screenshot_name": preview_path.name,
                "expires_at": expires_at,
            }

        return self.submit_call(_do, timeout=120.0)

    def execute_approved_submit(self, draft_id: int, edited_fields: list[FormFieldEntry]) -> dict:
        """Called ONLY by submitter.py AFTER hard approval-token verification."""
        def _do():
            sess = self._sessions.get(draft_id)
            if not sess or sess.expires_at < datetime.now(timezone.utc):
                return {
                    "status": "needs_manual_action",
                    "error": "Live browser session expired. Open the job URL and submit manually with your tailored PDF.",
                    "confirmation_screenshot_name": "",
                }

            page = sess.page
            target_frame = sess.target_frame or page
            # Check again for CAPTCHA / human gate before clicking Submit
            needs_human, reason = detect_human_gate(target_frame)
            if needs_human:
                return {
                    "status": "needs_manual_action",
                    "error": reason,
                    "confirmation_screenshot_name": "",
                }

            # Apply any edits the user made inside the Dashboard Approval Queue
            for f in edited_fields:
                if f.field_type in ("file", "select") or not f.selector or not f.value:
                    continue
                try:
                    loc = target_frame.locator(f.selector)
                    if loc.count() > 0 and loc.first.is_visible(timeout=500):
                        loc.first.fill(f.value)
                except Exception:
                    pass

            clicked = False
            for sel in sess.submit_selectors:
                try:
                    btn = target_frame.locator(sel)
                    if btn.count() > 0 and btn.first.is_visible(timeout=800):
                        btn.first.click()
                        clicked = True
                        break
                except Exception:
                    continue

            if not clicked:
                return {
                    "status": "needs_manual_action",
                    "error": "Could not locate Submit button safely. Click Submit directly in the open browser window.",
                    "confirmation_screenshot_name": "",
                }

            time.sleep(3.0)
            conf_path = SCREENSHOTS_DIR / f"draft_{draft_id}_confirmed.png"
            try:
                page.screenshot(path=str(conf_path), full_page=True)
            except Exception:
                pass

            # Post-submit CAPTCHA check
            post_gate, post_reason = detect_human_gate(page)
            if post_gate:
                return {
                    "status": "needs_manual_action",
                    "error": f"Post-submit check triggered: {post_reason}",
                    "confirmation_screenshot_name": conf_path.name if conf_path.exists() else "",
                }

            self._sessions.pop(draft_id, None)
            try:
                page.close()
            except Exception:
                pass
            return {
                "status": "submitted",
                "error": "",
                "confirmation_screenshot_path": str(conf_path),
                "confirmation_screenshot_name": conf_path.name if conf_path.exists() else "",
            }

        return self.submit_call(_do, timeout=90.0)

    def bring_to_front(self, draft_id: int, fallback_url: str = "") -> dict:
        def _do():
            sess = self._sessions.get(draft_id)
            if sess:
                try:
                    sess.page.bring_to_front()
                    return {"ok": True, "reopened": False}
                except Exception:
                    pass
            if fallback_url:
                ctx = self._ensure_browser()
                page = ctx.new_page()
                page.goto(fallback_url, wait_until="domcontentloaded", timeout=40000)
                page.bring_to_front()
                return {"ok": True, "reopened": True}
            return {"ok": False, "error": "No active session or URL"}

        return self.submit_call(_do, timeout=60.0)

    def close_session(self, draft_id: int) -> None:
        def _do():
            sess = self._sessions.pop(draft_id, None)
            if sess:
                try:
                    sess.page.close()
                except Exception:
                    pass
        try:
            self.submit_call(_do, timeout=15.0)
        except Exception:
            pass


playwright_worker = PlaywrightWorker()
