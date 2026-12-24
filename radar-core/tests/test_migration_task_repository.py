"""Backfill of `improvement_task.repository_id` on a database that already holds tasks."""

import sqlite3

from conftest import _run_migrations

BEFORE = "d81f3a6c5e27"


def test_linked_tasks_get_their_repository_and_unlinked_ones_stay_empty(tmp_path):
    path = tmp_path / "test.db"
    _run_migrations(f"sqlite:///{path}", BEFORE)
    db = sqlite3.connect(path)
    now = "2026-01-01 00:00:00"
    db.execute("INSERT INTO methodology_version VALUES (1, 'v', ?, NULL)", (now,))
    db.execute("INSERT INTO category VALUES (1, 1, 'Security', 1.0, 1)")
    db.execute(
        "INSERT INTO criterion (id, category_id, name, description, weight, scoring_model) "
        "VALUES (1, 1, 'c', 'd', 1.0, 'FIXED_SCALE')"
    )
    for n in (1, 2):
        db.execute("INSERT INTO repository VALUES (?, ?, ?, ?)", (n, f"r{n}", f"/tmp/r{n}", now))
        db.execute(
            "INSERT INTO audit "
            "(id, repository_id, commit_sha, is_dirty, audited_at, network_flags) "
            "VALUES (?, ?, ?, 0, ?, '{}')",
            (n, n, str(n) * 40, now),
        )
        db.execute(
            "INSERT INTO scoring_run (id, audit_id, methodology_version_id, scored_at) "
            "VALUES (?, ?, 1, ?)",
            (n, n, now),
        )
        db.execute(
            "INSERT INTO finding (id, scoring_run_id, criterion_id, severity, description, "
            "confidence, status, human_verdict, detected_at) "
            "VALUES (?, ?, 1, 'LOW', 'd', 'HIGH', 'OPEN', 'UNREVIEWED', ?)",
            (n, n, now),
        )
    for n in (1, 2, 3):
        db.execute(
            "INSERT INTO improvement_task (id, title, description, criterion_id, group_key, "
            "created_at) VALUES (?, 't', 'd', 1, ?, ?)",
            (n, f"key{n}", now),
        )
    db.executemany(
        "INSERT INTO finding_improvement_task_link (finding_id, improvement_task_id) VALUES (?, ?)",
        [(1, 1), (2, 2)],
    )
    db.commit()
    db.close()

    _run_migrations(f"sqlite:///{path}")

    db = sqlite3.connect(path)
    rows = db.execute("SELECT id, repository_id FROM improvement_task ORDER BY id").fetchall()
    links = db.execute("SELECT * FROM finding_improvement_task_link ORDER BY 1").fetchall()
    broken = db.execute("PRAGMA foreign_key_check").fetchall()
    db.close()
    assert links == [(1, 1), (2, 2)]
    assert broken == []
    assert rows == [(1, 1), (2, 2), (3, None)]
