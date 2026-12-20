from __future__ import annotations

import imaplib
import re
from email import message_from_bytes
from email.header import decode_header

from bs4 import BeautifulSoup

from app.config import settings
from app.services.discovery.base import DiscoveredJobDTO

JOB_LINK_RE = re.compile(
    r"https?://(?:boards\.greenhouse\.io|job-boards\.greenhouse\.io|jobs\.lever\.co|jobs\.ashbyhq\.com|jobs\.smartrecruiters\.com|apply\.workable\.com)[^\s\"'<>)]+",
    re.IGNORECASE,
)


def _decode_subject(raw: str) -> str:
    parts = decode_header(raw or "")
    out: list[str] = []
    for content, enc in parts:
        if isinstance(content, bytes):
            out.append(content.decode(enc or "utf-8", errors="ignore"))
        else:
            out.append(content)
    return " ".join(out)


def fetch_email_job_alerts(max_messages: int = 25) -> list[DiscoveredJobDTO]:
    """
    Optional IMAP reader for job alert digest emails (LinkedIn/Naukri/Indeed alerts).
    Reads inbox metadata/links ONLY — never scrapes restricted portals.
    """
    if not settings.IMAP_USER or not settings.IMAP_APP_PASSWORD:
        return []

    found: list[DiscoveredJobDTO] = []
    seen_urls: set[str] = set()

    with imaplib.IMAP4_SSL(settings.IMAP_HOST) as mail:
        mail.login(settings.IMAP_USER, settings.IMAP_APP_PASSWORD)
        mail.select("INBOX")
        status, data = mail.search(None, '(OR SUBJECT "job" SUBJECT "alert")')
        if status != "OK" or not data or not data[0]:
            return []

        ids = data[0].split()[-max_messages:]
        for msg_id in reversed(ids):
            st, msg_data = mail.fetch(msg_id, "(RFC822)")
            if st != "OK" or not msg_data or not msg_data[0]:
                continue
            raw_bytes = msg_data[0][1]
            if not isinstance(raw_bytes, bytes):
                continue
            msg = message_from_bytes(raw_bytes)
            subject = _decode_subject(msg.get("Subject", ""))
            body_html = ""
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    if ctype in ("text/html", "text/plain"):
                        payload = part.get_payload(decode=True)
                        if payload:
                            body_html += "\n" + payload.decode(part.get_content_charset() or "utf-8", errors="ignore")
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body_html = payload.decode(msg.get_content_charset() or "utf-8", errors="ignore")

            links = set(JOB_LINK_RE.findall(body_html))
            soup = BeautifulSoup(body_html, "html.parser")
            anchor_text_map = {}
            for a in soup.find_all("a", href=True):
                href = a["href"]
                txt = " ".join(a.get_text().split())
                if txt and len(txt) >= 4:
                    anchor_text_map[href] = txt

            for link in links:
                if link in seen_urls:
                    continue
                seen_urls.add(link)
                title = anchor_text_map.get(link) or subject[:120] or "Job Alert Role"
                found.append(
                    DiscoveredJobDTO(
                        title=title[:200],
                        company="From Email Alert",
                        url=link,
                        apply_url=link,
                        location="",
                        jd_raw="",
                        ats_type="unknown",
                        source_name="email_alert",
                    )
                )
    return found
