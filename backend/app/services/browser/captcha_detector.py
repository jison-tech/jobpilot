from __future__ import annotations

import re

BLOCK_TEXT_RE = re.compile(
    r"(verify you are human|are you a robot|i am not a robot|complete the captcha|"
    r"security check|unusual traffic|access denied|sign in to continue|log in to apply|"
    r"two-factor authentication|enter verification code|one-time password|otp)",
    re.IGNORECASE,
)


def detect_human_gate(page) -> tuple[bool, str]:
    """
    Detects CAPTCHA, anti-bot gates, login walls, or OTP/2FA prompts.
    NEVER attempts to solve or bypass them.
    """
    try:
        # Check common CAPTCHA iframe selectors
        iframe_checks = [
            ("iframe[src*='recaptcha']", "reCAPTCHA detected — complete manually in browser"),
            ("iframe[src*='hcaptcha']", "hCaptcha detected — complete manually in browser"),
            ("iframe[src*='challenges.cloudflare.com']", "Cloudflare Turnstile detected — complete manually"),
            (".g-recaptcha", "reCAPTCHA widget detected — complete manually"),
            (".h-captcha", "hCaptcha widget detected — complete manually"),
        ]
        for selector, reason in iframe_checks:
            loc = page.locator(selector)
            if loc.count() > 0:
                try:
                    if loc.first.is_visible(timeout=500):
                        return True, reason
                except Exception:
                    return True, reason

        # Password field on application URL usually indicates login wall
        pw = page.locator("input[type='password']")
        if pw.count() > 0:
            try:
                if pw.first.is_visible(timeout=400):
                    return True, "Login wall detected — sign in manually in browser"
            except Exception:
                pass

        body_text = (page.inner_text("body") or "")[:5000]
        match = BLOCK_TEXT_RE.search(body_text)
        if match:
            return True, f"Manual verification required ({match.group(0)})"
    except Exception:
        pass
    return False, ""
