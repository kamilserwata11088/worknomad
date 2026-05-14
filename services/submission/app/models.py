import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)

    name: Mapped[str] = mapped_column("full_name", String(200), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    place_of_living: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    gender: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    country_of_origin: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    photo_object_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    photo_content_type: Mapped[str] = mapped_column(String(128), nullable=False)

    classification_label: Mapped[str] = mapped_column(String(256), nullable=False)
    classification_confidence: Mapped[float] = mapped_column(Float, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
