from __future__ import annotations

from pathlib import Path

from app.schemas.application import FormFieldEntry
from app.schemas.profile import MasterProfileData
from app.services.browser.adapters.base import (
    flag_unfilled_required_inputs,
    try_fill,
    try_upload_resume,
)


class LeverAdapter:
    name = "lever"
    submit_selectors = [
        "#btn-submit",
        "button[type='submit']:has-text('Submit')",
    ]

    def fill_without_submit(
        self,
        page,
        profile: MasterProfileData,
        resume_pdf_path: Path | None,
    ) -> list[FormFieldEntry]:
        filled: list[FormFieldEntry] = []
        checks = [
            (["input[name='name']"], profile.contact.full_name, "full_name", "Full Name"),
            (["input[name='email']", "input[type='email']"], profile.contact.email, "email", "Email"),
            (["input[name='phone']", "input[type='tel']"], profile.contact.phone, "phone", "Phone"),
            (["input[name='location']"], profile.contact.location, "location", "Location"),
            (["input[name='urls[LinkedIn]']", "input[name*='linkedin' i]"], profile.contact.linkedin_url, "linkedin", "LinkedIn URL"),
            (["input[name='urls[GitHub]']", "input[name*='github' i]"], profile.contact.github_url, "github", "GitHub URL"),
            (["input[name='urls[Portfolio]']", "input[name*='portfolio' i]"], profile.contact.portfolio_url, "portfolio", "Portfolio URL"),
        ]
        for selectors, val, fid, label in checks:
            entry = try_fill(page, selectors, val, fid, label)
            if entry:
                filled.append(entry)

        resume_entry = try_upload_resume(page, ["input[name='resume']", "#resume-upload-input", "input[type='file']"], resume_pdf_path)
        if resume_entry:
            filled.append(resume_entry)

        used = {f.selector for f in filled if f.selector}
        filled.extend(flag_unfilled_required_inputs(page, used))
        return filled
