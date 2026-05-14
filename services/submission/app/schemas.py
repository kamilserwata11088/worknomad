from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from app.sanitize import sanitize_metadata_text


class SubmissionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    age: int = Field(ge=1, le=120)
    place_of_living: str = Field(min_length=1, max_length=256)
    gender: str = Field(min_length=1, max_length=64)
    country_of_origin: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("name", "place_of_living", "gender", "country_of_origin", "description")
    @classmethod
    def strip_and_sanitize(cls, v: str | None, info: ValidationInfo) -> str | None:
        if v is None:
            return None
        limits = {
            "name": 200,
            "place_of_living": 256,
            "gender": 64,
            "country_of_origin": 128,
            "description": 4000,
        }
        key = info.field_name
        return sanitize_metadata_text(v, max_len=limits[key])


class SubmissionOut(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    age: int
    place_of_living: str
    gender: str
    country_of_origin: str
    description: str | None
    classification_label: str
    classification_confidence: float
    created_at: datetime

    model_config = {"from_attributes": True}


class SubmissionAdminOut(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    age: int
    place_of_living: str
    gender: str
    country_of_origin: str
    description: str | None
    photo_object_key: str
    photo_content_type: str
    classification_label: str
    classification_confidence: float
    created_at: datetime

    model_config = {"from_attributes": True}
