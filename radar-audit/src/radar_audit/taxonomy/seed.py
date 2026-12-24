"""Seed the quality framework taxonomy (categories and criteria) from YAML into the database."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from radar_core.db import persisted_id
from radar_core.enums import ScoringModel
from radar_core.models.methodology import Category, Criterion, MethodologyVersion
from sqlmodel import Session, select

TAXONOMY_PATH = Path(__file__).parent / "quality_framework_v1_0.yaml"


def seed_taxonomy(session: Session, yaml_path: Path = TAXONOMY_PATH) -> MethodologyVersion:
    """Seed a MethodologyVersion + its Categories/Criteria from `yaml_path`, once.

    If a MethodologyVersion with the same version_label already exists, it is
    returned as-is and nothing is re-inserted.
    """
    data: dict[str, Any] = yaml.safe_load(yaml_path.read_text())
    version_label = data["version_label"]

    existing = session.exec(
        select(MethodologyVersion).where(MethodologyVersion.version_label == version_label)
    ).first()
    if existing is not None:
        return existing

    origins = _criterion_origins(session)
    methodology_version = MethodologyVersion(version_label=version_label, notes=data.get("notes"))
    session.add(methodology_version)
    session.flush()

    for category_data in data["categories"]:
        category = Category(
            methodology_version_id=persisted_id(methodology_version),
            name=category_data["name"],
            weight=category_data["weight"],
            order=category_data["order"],
        )
        session.add(category)
        session.flush()

        for criterion_data in category_data["criteria"]:
            criterion = Criterion(
                category_id=persisted_id(category),
                name=criterion_data["name"],
                description=criterion_data["description"],
                weight=criterion_data["weight"],
                scoring_model=ScoringModel(criterion_data["scoring_model"]),
                origin_id=origins.get((category.name, criterion_data["name"])),
            )
            session.add(criterion)

    session.commit()
    session.refresh(methodology_version)
    return methodology_version


def _criterion_origins(session: Session) -> dict[tuple[str, str], int | None]:
    """Stable id of every known criterion, by (category, name).

    shortcut: matched by name, so a renamed or moved criterion starts a new identity and
    loses its verdicts; give the taxonomy file an explicit former name when that happens.
    """
    rows = session.exec(
        select(Category, Criterion).join(Criterion, Criterion.category_id == Category.id)  # type: ignore[arg-type]
    ).all()
    return {(category.name, criterion.name): criterion.stable_id for category, criterion in rows}


def sync_implemented_criteria(
    session: Session,
    methodology_version: MethodologyVersion,
    implemented: set[tuple[str, str]],
) -> None:
    """Flag each criterion of the version as implemented iff its (category, name) is given."""
    rows = session.exec(
        select(Category, Criterion)
        .join(Criterion, Criterion.category_id == Category.id)  # type: ignore[arg-type]
        .where(Category.methodology_version_id == methodology_version.id)
    ).all()
    for category, criterion in rows:
        flag = (category.name, criterion.name) in implemented
        if criterion.implemented != flag:
            criterion.implemented = flag
            session.add(criterion)
    session.commit()
