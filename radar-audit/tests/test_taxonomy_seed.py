from pathlib import Path

import yaml
from radar_audit.taxonomy.seed import TAXONOMY_PATH, seed_taxonomy
from radar_core.enums import ScoringModel
from radar_core.models.methodology import Category, Criterion, MethodologyVersion
from sqlmodel import select

SAMPLE_YAML = Path(__file__).parent / "fixtures" / "taxonomy_sample.yaml"


def test_seed_taxonomy_creates_version_categories_and_criteria(db_session):
    seed_taxonomy(db_session, yaml_path=SAMPLE_YAML)

    version = db_session.exec(
        select(MethodologyVersion).where(MethodologyVersion.version_label == "Sample Taxonomy v0.1")
    ).first()
    assert version is not None

    categories = db_session.exec(
        select(Category).where(Category.methodology_version_id == version.id)
    ).all()
    assert len(categories) == 2

    criteria = db_session.exec(
        select(Criterion).where(Criterion.category_id.in_([c.id for c in categories]))
    ).all()
    assert len(criteria) == 3
    assert {c.scoring_model for c in criteria} == {
        ScoringModel.FIXED_SCALE,
        ScoringModel.STATUS_4STATE,
    }


def test_seed_taxonomy_is_idempotent(db_session):
    first = seed_taxonomy(db_session, yaml_path=SAMPLE_YAML)
    second = seed_taxonomy(db_session, yaml_path=SAMPLE_YAML)

    assert first.id == second.id

    versions = db_session.exec(
        select(MethodologyVersion).where(MethodologyVersion.version_label == "Sample Taxonomy v0.1")
    ).all()
    assert len(versions) == 1

    categories = db_session.exec(
        select(Category).where(Category.methodology_version_id == first.id)
    ).all()
    assert len(categories) == 2


def test_seed_taxonomy_default_path_loads_the_real_catalog(db_session):
    version = seed_taxonomy(db_session)

    assert version.version_label == "Quality Framework v1.2"

    categories = db_session.exec(
        select(Category).where(Category.methodology_version_id == version.id)
    ).all()
    assert len(categories) == 15

    criteria = db_session.exec(
        select(Criterion).where(Criterion.category_id.in_([c.id for c in categories]))
    ).all()
    assert len(criteria) == 52

    for category in categories:
        category_criteria = [c for c in criteria if c.category_id == category.id]
        assert len(category_criteria) > 0

    # ADR 0017: below three criteria of its own, a category weighs less.
    lighter = {
        "Documentation": 4.1,
        "API / UX / product quality": 4.1,
        "Configuration management": 4.1,
        "Technical debt": 4.1,
        "Performance": 2.05,
        "Testing & reliability": 10.0,
        "Security": 10.0,
    }
    assert {c.name: c.weight for c in categories} == {
        c.name: lighter.get(c.name, 6.15) for c in categories
    }

    assert TAXONOMY_PATH.exists()


def test_sync_implemented_criteria_flags_exactly_the_given_criteria(db_session):
    from radar_audit.taxonomy.seed import sync_implemented_criteria

    version = seed_taxonomy(db_session, yaml_path=SAMPLE_YAML)
    criteria = db_session.exec(select(Criterion)).all()
    category = db_session.get(Category, criteria[0].category_id)
    chosen = (category.name, criteria[0].name)

    sync_implemented_criteria(db_session, version, {chosen})
    sync_implemented_criteria(db_session, version, {chosen})

    flagged = {c.name for c in db_session.exec(select(Criterion)).all() if c.implemented}
    assert flagged == {criteria[0].name}


def _seed_as(db_session, tmp_path, label, *, add_criterion=None):
    content = SAMPLE_YAML.read_text().replace("Sample Taxonomy v0.1", label)
    data = yaml.safe_load(content)
    if add_criterion:
        data["categories"][0]["criteria"].append(
            {**data["categories"][0]["criteria"][0], "name": add_criterion}
        )
    path = tmp_path / f"{label}.yaml"
    path.write_text(yaml.safe_dump(data))
    version = seed_taxonomy(db_session, yaml_path=path)
    rows = db_session.exec(
        select(Category, Criterion)
        .join(Criterion, Criterion.category_id == Category.id)
        .where(Category.methodology_version_id == version.id)
    ).all()
    return {(category.name, criterion.name): criterion for category, criterion in rows}


def test_a_criterion_keeps_its_stable_id_across_every_later_version(db_session, tmp_path):
    first = _seed_as(db_session, tmp_path, "v1")
    second = _seed_as(db_session, tmp_path, "v2")
    third = _seed_as(db_session, tmp_path, "v3")

    assert all(criterion.origin_id is None for criterion in first.values())
    for key, criterion in first.items():
        assert len({criterion.id, second[key].id, third[key].id}) == 3
        assert criterion.id == second[key].stable_id == third[key].stable_id


def test_a_criterion_added_by_a_later_version_is_its_own_origin(db_session, tmp_path):
    _seed_as(db_session, tmp_path, "v1")
    second = _seed_as(db_session, tmp_path, "v2", add_criterion="Brand new")

    added = next(c for (_, name), c in second.items() if name == "Brand new")
    assert added.origin_id is None
    assert added.stable_id == added.id


def test_v1_1_keeps_the_categories_criteria_and_weights_of_v1_0(db_session):
    old = seed_taxonomy(db_session, TAXONOMY_PATH.with_name("quality_framework_v1_0.yaml"))
    new = seed_taxonomy(db_session, TAXONOMY_PATH.with_name("quality_framework_v1_1.yaml"))

    def rows(version):
        return db_session.exec(
            select(Category.name, Category.weight, Criterion.name, Criterion.weight)
            .join(Criterion, Criterion.category_id == Category.id)
            .where(Category.methodology_version_id == version.id)
            .order_by(Criterion.id)
        ).all()

    assert rows(new) == rows(old)
    new_criteria = db_session.exec(
        select(Criterion)
        .join(Category, Category.id == Criterion.category_id)
        .where(Category.methodology_version_id == new.id)
    ).all()
    assert all(criterion.origin_id is not None for criterion in new_criteria)


def test_v1_2_only_adds_secrets_never_hardcoded_to_v1_1(db_session):
    old = seed_taxonomy(db_session, TAXONOMY_PATH.with_name("quality_framework_v1_1.yaml"))
    new = seed_taxonomy(db_session)

    def criteria(version):
        return {
            (category, criterion.name): criterion
            for category, criterion in db_session.exec(
                select(Category.name, Criterion)
                .join(Criterion, Criterion.category_id == Category.id)
                .where(Category.methodology_version_id == version.id)
            ).all()
        }

    before, after = criteria(old), criteria(new)
    added = ("Configuration management", "Secrets never hardcoded")
    assert after.keys() - before.keys() == {added}
    assert before.keys() <= after.keys()
    # Same identity, so human verdicts carry over.
    assert all(after[key].stable_id == before[key].stable_id for key in before)
