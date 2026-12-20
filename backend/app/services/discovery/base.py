from __future__ import annotations

from dataclasses import dataclass

from bs4 import BeautifulSoup


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    if "<" not in html_text:
        return html_text.strip()
    soup = BeautifulSoup(html_text, "html.parser")
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


@dataclass
class DiscoveredJobDTO:
    title: str
    company: str
    url: str
    apply_url: str
    location: str
    department: str = ""
    jd_raw: str = ""
    ats_type: str = "unknown"
    ats_job_id: str = ""
    source_name: str = ""
