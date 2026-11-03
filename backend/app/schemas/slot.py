from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SlotCreateRequest(BaseModel):
    starts_at: datetime
    ends_at: datetime
    format: Literal["online", "offline"]

    @model_validator(mode="after")
    def validate_interval(self) -> "SlotCreateRequest":
        if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None:
            raise ValueError("Slot times must include a timezone")
        if self.ends_at <= self.starts_at:
            raise ValueError("Slot end must be after its start")
        return self


class SlotUpdateRequest(SlotCreateRequest):
    version: int = Field(ge=1)


class SlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    psychologist_id: int
    starts_at: datetime
    ends_at: datetime
    format: str
    status: str
    version: int
