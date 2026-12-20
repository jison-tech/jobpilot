from __future__ import annotations

from pydantic import BaseModel, Field


class FormFieldEntry(BaseModel):
    field_id: str
    label: str
    selector: str = ""
    field_type: str = "text"  # text|textarea|select|radio|checkbox|file
    value: str = ""
    confidence: float = 1.0
    is_uncertain: bool = False
    note: str = ""


class PrepareApplicationRequest(BaseModel):
    job_id: int
    resume_variant_id: int | None = None
    allow_ungrounded_override: bool = False


class DraftFieldsUpdateRequest(BaseModel):
    fields: list[FormFieldEntry] = Field(default_factory=list)


class ApproveSubmitRequest(BaseModel):
    confirm_approval: bool = False
    fields: list[FormFieldEntry] | None = None
