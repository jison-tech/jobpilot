from __future__ import annotations

from pathlib import Path

from app.schemas.application import FormFieldEntry
from app.schemas.profile import MasterProfileData
from app.services.browser.adapters.base import (
    flag_unfilled_required_inputs,
    split_name,
    try_fill,
    try_upload_resume,
)


class GenericAdapter:
    name = "generic"
    submit_selectors = [
        "button[type='submit']:has-text('Submit')",
        "button[type='submit']:has-text('Apply')",
        "input[type='submit']",
    ]

    def fill_without_submit(
        self,
        page,
        profile: MasterProfileData,
        resume_pdf_path: Path | None,
    ) -> list[FormFieldEntry]:
        first, last = split_name(profile.contact.full_name)
        filled: list[FormFieldEntry] = []

        checks = [
            (["input[name*='first' i]", "input[id*='first' i]", "input[placeholder*='First' i]"], first, "first_name", "First Name"),
            (["input[name*='last' i]", "input[id*='last' i]", "input[placeholder*='Last' i]"], last, "last_name", "Last Name"),
            (["input[name='name' i]", "input[placeholder*='Full name' i]"], profile.contact.full_name, "full_name", "Full Name"),
            (["input[type='email']", "input[name*='email' i]"], profile.contact.email, "email", "Email"),
            (["input[type='tel']", "input[name*='phone' i]", "input[name*='mobile' i]"], profile.contact.phone, "phone", "Phone"),
            (["input[name*='linkedin' i]"], profile.contact.linkedin_url, "linkedin", "LinkedIn URL"),
            (["input[name*='github' i]"], profile.contact.github_url, "github", "GitHub URL"),
            (["input[name*='portfolio' i]", "input[name*='website' i]"], profile.contact.portfolio_url, "portfolio", "Portfolio URL"),
        ]
        for selectors, val, fid, label in checks:
            entry = try_fill(page, selectors, val, fid, label)
            if entry:
                filled.append(entry)

        resume_entry = try_upload_resume(page, ["input[type='file'][name*='resume' i]", "input[type='file']"], resume_pdf_path)
        if resume_entry:
            filled.append(resume_entry)

        used = {f.selector for f in filled if f.selector}
        filled.extend(flag_unfilled_required_inputs(page, used))
        return filled
