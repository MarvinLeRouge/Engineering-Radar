"""ORM models for the scoring methodology: versions, categories and criteria."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Column
from sqlalchemy import Enum as SAEnum
from sqlmodel import Field, SQLModel

from radar_core.enums import ScoringModel
from radar_core.types import UTCDateTime


class MethodologyVersion(SQLModel, table=True):
    """A labelled, frozen version of the scoring methodology."""

    __tablename__ = "methodology_version"

    id: int | None = Field(default=None, primary_key=True)
    version_label: str = Field(unique=True, index=True)
    frozen_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(UTCDateTime(), nullable=False),
    )
    notes: str | None = None


class Category(SQLModel, table=True):
    """A weighted group of criteria within a methodology version."""

    __tablename__ = "category"

    id: int | None = Field(default=None, primary_key=True)
    methodology_version_id: int = Field(foreign_key="methodology_version.id", index=True)
    name: str
    weight: float
    order: int


class Criterion(SQLModel, table=True):
    """A single scored check within a category, with its weight and scoring model."""

    __tablename__ = "criterion"

    id: int | None = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="category.id", index=True)
    name: str
    description: str
    weight: float
    scoring_model: ScoringModel = Field(
        sa_column=Column(
            SAEnum(
                ScoringModel,
                create_constraint=True,
                validate_strings=True,
                name="ck_criterion_scoring_model_valid",
            ),
            nullable=False,
        )
    )
    # Whether radar-audit has a normalizer for this criterion; synced from its registry on score.
    implemented: bool = Field(default=False)
    # The same criterion in the first methodology version that had it; None when this is it.
    origin_id: int | None = Field(default=None, foreign_key="criterion.id")

    @property
    def stable_id(self) -> int | None:
        """Id shared by this criterion across methodology versions, used in fingerprints."""
        return self.id if self.origin_id is None else self.origin_id
