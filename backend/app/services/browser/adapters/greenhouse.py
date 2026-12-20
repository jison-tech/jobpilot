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


class GreenhouseAdapter:
    name = "greenhouse"
    submit_selectors = [
        "#submit_app",
        "button[type='submit']:has-text('Submit application')",
        "button[type='submit']:has-text('Submit')",
        "input[type='submit'][value*='Submit']",
    ]

    def fill_without_submit(
        self,
        page,
        profile: MasterProfileData,
        resume_pdf_path: Path | None,
    ) -> list[FormFieldEntry]:
        first, last = split_name(profile.contact.full_name)
        filled: list[FormFieldEntry] = []

        edu = profile.education[0] if profile.education else None
        checks = [
            (["#first_name", "input[name*='first_name']", "input[aria-label='First Name']", "input[autocomplete='given-name']"], first, "first_name", "First Name"),
            (["#last_name", "input[name*='last_name']", "input[aria-label='Last Name']", "input[autocomplete='family-name']"], last, "last_name", "Last Name"),
            (["#preferred_name", "input[aria-label*='Preferred' i]"], first, "preferred_name", "Preferred First Name"),
            (["#email", "input[type='email']", "input[aria-label='Email']", "input[name*='email']"], profile.contact.email, "email", "Email"),
            (["#phone", "input[type='tel']", "input[aria-label='Phone']", "input[name*='phone']"], profile.contact.phone, "phone", "Phone"),
            (["input[name*='linkedin']", "input[aria-label*='LinkedIn' i]"], profile.contact.linkedin_url, "linkedin", "LinkedIn URL"),
            (["input[name*='github']", "input[aria-label*='GitHub' i]"], profile.contact.github_url, "github", "GitHub URL"),
            (["input[name*='website']", "input[name*='portfolio']", "input[aria-label*='Website' i]", "input[aria-label*='Portfolio' i]"], profile.contact.portfolio_url or profile.contact.github_url, "portfolio", "Website / Portfolio URL"),
        ]
        if edu:
            checks.append((["#start-year--0", "input[aria-label='Start date year']"], edu.start_year, "edu_start_year", "Education Start Year"))
            checks.append((["#end-year--0", "input[aria-label='End date year']"], edu.grad_year, "edu_end_year", "Education End Year"))

        for selectors, val, fid, label in checks:
            entry = try_fill(page, selectors, val, fid, label)
            if entry:
                filled.append(entry)

        resume_entry = try_upload_resume(page, ["#resume", "input[type='file'][name*='resume' i]", "input[type='file']"], resume_pdf_path)
        if resume_entry:
            filled.append(resume_entry)

        # Flag React-Select / combobox fields like Country, Location, School, Degree, Discipline
        used = {f.selector for f in filled if f.selector}
        combo_checks = [
            ("#country", "Country", "India"),
            ("#candidate-location", "Location (City)", profile.contact.location),
            ("#school--0", "School", edu.institution if edu else ""),
            ("#degree--0", "Degree", edu.degree if edu else ""),
            ("#discipline--0", "Discipline", edu.branch if edu else ""),
        ]
        for sel, lbl, suggested in combo_checks:
            try:
                loc = page.locator(sel)
                if loc.count() > 0 and loc.first.is_visible(timeout=400):
                    filled.append(
                        FormFieldEntry(
                            field_id=f"combo_{sel.lstrip('#')}",
                            label=lbl,
                            selector=sel,
                            field_type="select",
                            value=suggested,
                            confidence=0.45,
                            is_uncertain=True,
                            note="Autocomplete dropdown — please select the matching option in the browser window.",
                        )
                    )
                    used.add(sel)
            except Exception:
                continue

        filled.extend(flag_unfilled_required_inputs(page, used))
        return filled
