from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.schemas.application import FormFieldEntry
from app.schemas.profile import MasterProfileData


class FormAdapter(Protocol):
    """Adapters may ONLY fill fields and attach the resume — NEVER click Submit."""

    name: str
    submit_selectors: list[str]

    def fill_without_submit(
        self,
        page,
        profile: MasterProfileData,
        resume_pdf_path: Path | None,
    ) -> list[FormFieldEntry]: ...


def split_name(full_name: str) -> tuple[str, str]:
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def try_fill(page, selectors: list[str], value: str, field_id: str, label: str) -> FormFieldEntry | None:
    if not value:
        return None
    for sel in selectors:
        try:
            loc = page.locator(sel)
            if loc.count() > 0 and loc.first.is_visible(timeout=600):
                loc.first.fill(value)
                return FormFieldEntry(
                    field_id=field_id,
                    label=label,
                    selector=sel,
                    field_type="text",
                    value=value,
                    confidence=0.95,
                    is_uncertain=False,
                )
        except Exception:
            continue
    return None


def try_upload_resume(page, selectors: list[str], pdf_path: Path | None) -> FormFieldEntry | None:
    if not pdf_path or not pdf_path.exists():
        return None
    for sel in selectors:
        try:
            loc = page.locator(sel)
            if loc.count() > 0:
                loc.first.set_input_files(str(pdf_path))
                return FormFieldEntry(
                    field_id="resume_pdf",
                    label="Resume PDF",
                    selector=sel,
                    field_type="file",
                    value=pdf_path.name,
                    confidence=1.0,
                    is_uncertain=False,
                )
        except Exception:
            continue
    return None


def flag_unfilled_required_inputs(page, already_filled_selectors: set[str]) -> list[FormFieldEntry]:
    """Scans remaining visible required inputs/textareas so the dashboard flags them for review."""
    uncertain: list[FormFieldEntry] = []
    try:
        items = page.evaluate(
            """() => {
                const els = Array.from(document.querySelectorAll('input[required], textarea[required], select[required], input[aria-required="true"], textarea[aria-required="true"]'));
                return els.slice(0, 30).map((el, idx) => {
                    const id = el.id || '';
                    if (id.startsWith('ot-') || id.startsWith('select-all') || id === 'vendor-search-handler' || id === 'chkbox-id') {
                        return null;
                    }
                    let label = '';
                    if (id) {
                        const lbl = document.querySelector(`label[for="${CSS.escape(id)}"]`);
                        if (lbl) label = lbl.innerText.trim();
                    }
                    if (!label) {
                        const parentLbl = el.closest('label');
                        if (parentLbl) label = parentLbl.innerText.trim();
                    }
                    if (!label) label = el.getAttribute('aria-label') || el.placeholder || el.name || `Required Field ${idx+1}`;
                    const selector = id ? `#${CSS.escape(id)}` : (el.name ? `[name="${el.name}"]` : '');
                    return {
                        tag: el.tagName.toLowerCase(),
                        type: el.type || 'text',
                        name: el.name || id || `req_${idx}`,
                        label: label.slice(0, 120),
                        selector,
                        value: el.value || ''
                    };
                }).filter(Boolean);
            }"""
        )
        for item in items:
            if item["selector"] in already_filled_selectors:
                continue
            if item["type"] == "file" or item["value"].strip():
                continue
            uncertain.append(
                FormFieldEntry(
                    field_id=f"uncertain_{item['name']}",
                    label=item["label"],
                    selector=item["selector"],
                    field_type="textarea" if item["tag"] == "textarea" else item["type"],
                    value="",
                    confidence=0.2,
                    is_uncertain=True,
                    note="Required field needs your answer before submitting.",
                )
            )
    except Exception:
        pass
    return uncertain
