from __future__ import annotations

from pydantic import BaseModel, Field


class TableSetterInvocationSettings(BaseModel):
    modify_text: bool = Field(
        default=False,
        description="Also rebuild the top-level text field when text_as_html changes.",
    )
