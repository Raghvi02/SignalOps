"""Pydantic request/response models.

Pydantic validates incoming JSON against these classes -- type errors,
out-of-range values, and unknown fields are auto-rejected with a 422
response. This is our first line of defense against bad input.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str = Field(min_length=1, max_length=128)
    type: str = Field(min_length=1, max_length=64)
    severity: Literal["debug", "info", "warning", "error", "critical"] = "info"
    message: str = Field(default="", max_length=2000)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service: str
    type: str
    severity: str
    message: str
    created_at: datetime


class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=256)
    severity: Literal["low", "medium", "high", "critical"] = "medium"


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service: str
    title: str
    severity: str
    status: str
    opened_at: datetime
