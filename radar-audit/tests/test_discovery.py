from radar_audit.discovery import SubProject, discover_subprojects

from tests.git_helpers import init_git_repo


def test_single_python_repo_yields_one_subproject_at_root(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"pyproject.toml": "[project]\nname='x'\n"})

    result = discover_subprojects(repo_path)

    assert result == [SubProject(path=repo_path, stack="python")]


def test_repo_with_no_manifest_yields_one_unknown_subproject(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"README.md": "hello\n"})

    result = discover_subprojects(repo_path)

    assert result == [SubProject(path=repo_path, stack="unknown")]


def test_monorepo_with_first_level_manifests_yields_one_subproject_per_dir(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "backend/pyproject.toml": "[project]\nname='backend'\n",
            "frontend/package.json": "{}\n",
        },
    )

    result = discover_subprojects(repo_path)

    assert sorted(result, key=lambda sp: sp.path) == sorted(
        [
            SubProject(path=repo_path / "backend", stack="python"),
            SubProject(path=repo_path / "frontend", stack="javascript"),
        ],
        key=lambda sp: sp.path,
    )


def test_root_and_first_level_manifests_both_detected(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "pyproject.toml": "[project]\nname='root'\n",
            "radar-core/pyproject.toml": "[project]\nname='radar-core'\n",
        },
    )

    result = discover_subprojects(repo_path)

    assert sorted(result, key=lambda sp: sp.path) == sorted(
        [
            SubProject(path=repo_path, stack="python"),
            SubProject(path=repo_path / "radar-core", stack="python"),
        ],
        key=lambda sp: sp.path,
    )


def test_php_manifest_detected(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(repo_path, files={"composer.json": "{}\n"})

    result = discover_subprojects(repo_path)

    assert result == [SubProject(path=repo_path, stack="php")]


def test_requirements_txt_maps_to_python_and_does_not_duplicate(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "pyproject.toml": "[project]\nname='x'\n",
            "requirements.txt": "requests\n",
        },
    )

    result = discover_subprojects(repo_path)

    assert result == [SubProject(path=repo_path, stack="python")]


def test_dot_directories_are_ignored(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "README.md": "hello\n",
            ".venv/pyvenv.cfg": "home = /usr\n",
        },
    )

    result = discover_subprojects(repo_path)

    assert result == [SubProject(path=repo_path, stack="unknown")]


# --- workspace members (FEAT-058) ---

_PNPM_WORKSPACE = "packages:\n  - 'apps/*'\n  - 'packages/*'\n"


def _paths(result):
    return [(sp.path, sp.stack) for sp in result]


def test_pnpm_workspace_members_two_levels_deep_are_subprojects(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": "{}\n",
            "pnpm-workspace.yaml": _PNPM_WORKSPACE,
            "apps/api/package.json": "{}\n",
            "apps/web/package.json": "{}\n",
            "packages/shared/package.json": "{}\n",
        },
    )

    result = discover_subprojects(repo_path)

    assert _paths(result) == [
        (repo_path, "javascript"),
        (repo_path / "apps/api", "javascript"),
        (repo_path / "apps/web", "javascript"),
        (repo_path / "packages/shared", "javascript"),
    ]


def test_package_json_workspaces_array_is_expanded(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": '{"workspaces": ["apps/*"]}\n',
            "apps/api/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "apps/api", "javascript"),
    ]


def test_package_json_workspaces_object_form_is_expanded(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": '{"workspaces": {"packages": ["libs/*"]}}\n',
            "libs/core/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "libs/core", "javascript"),
    ]


def test_a_matching_directory_without_manifest_is_not_a_subproject(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": "{}\n",
            "pnpm-workspace.yaml": _PNPM_WORKSPACE,
            "apps/docs/README.md": "docs\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [(repo_path, "javascript")]


def test_a_first_level_member_is_not_listed_twice(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": '{"workspaces": ["frontend"]}\n',
            "frontend/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "frontend", "javascript"),
    ]


def test_node_modules_and_dot_directories_are_never_members(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": '{"workspaces": ["**"]}\n',
            "apps/api/package.json": "{}\n",
            "apps/api/node_modules/dep/package.json": "{}\n",
            ".cache/tool/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "apps/api", "javascript"),
    ]


def test_negated_workspace_patterns_exclude_members(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": "{}\n",
            "pnpm-workspace.yaml": "packages:\n  - 'packages/*'\n  - '!packages/legacy'\n",
            "packages/core/package.json": "{}\n",
            "packages/legacy/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "packages/core", "javascript"),
    ]


def test_patterns_escaping_the_repository_are_ignored(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={"package.json": "{}\n", "pnpm-workspace.yaml": "packages:\n  - '../*'\n"},
    )
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "package.json").write_text("{}\n")

    assert _paths(discover_subprojects(repo_path)) == [(repo_path, "javascript")]


def test_unreadable_workspace_declarations_fall_back_to_first_level_discovery(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": '{"workspaces": 42',
            "pnpm-workspace.yaml": "packages: [unclosed\n",
            "frontend/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "frontend", "javascript"),
    ]


def test_a_symlink_to_a_directory_outside_the_repository_is_not_a_member(tmp_path):
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={"package.json": "{}\n", "pnpm-workspace.yaml": "packages:\n  - 'apps/*'\n"},
    )
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "package.json").write_text("{}\n")
    (repo_path / "apps").mkdir()
    (repo_path / "apps" / "linked").symlink_to(tmp_path / "outside")

    assert _paths(discover_subprojects(repo_path)) == [(repo_path, "javascript")]


def test_pnpm_workspace_file_takes_precedence_over_package_json_workspaces(tmp_path):
    """pnpm ignores package.json workspaces, so the pnpm file is the only declaration read."""
    repo_path = tmp_path / "repo"
    init_git_repo(
        repo_path,
        files={
            "package.json": '{"workspaces": ["libs/*"]}\n',
            "pnpm-workspace.yaml": "packages:\n  - 'apps/*'\n",
            "apps/api/package.json": "{}\n",
            "libs/core/package.json": "{}\n",
        },
    )

    assert _paths(discover_subprojects(repo_path)) == [
        (repo_path, "javascript"),
        (repo_path / "apps/api", "javascript"),
    ]
