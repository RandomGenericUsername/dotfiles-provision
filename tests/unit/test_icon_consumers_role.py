"""REQ-155: the icon-consumer composition + corpus projection gates.

Two failure classes are covered here:

* BUG-003 — the deployed `icons.json` drifts from the deployed corpus mapping.
  The wire artifact is `{"schemaVersion": 2, **groups}` serialised with
  `json.dumps(indent=2, sort_keys=True)` + a trailing newline (the runtime's
  `domain/icon_corpus.py`), so a hand-edited manifest fails.
* REQ-152 — a consumer declaration names a group/surface the corpus does not
  serve, or the composed `<install>/icon-consumers/` directory is stale. The
  composing role and verify share ONE implementation (`files/icon_rules.py`).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.slow

_ENGINE_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ENGINE_ROOT / "ansible/roles/icon_consumers/files/icon_rules.py"
_ROLE = _ENGINE_ROOT / "ansible/roles/icon_consumers"
_VERIFY_ROLE = _ENGINE_ROOT / "ansible/roles/verify"
_PLAYBOOK = _ENGINE_ROOT / "ansible/playbooks/icon-consumers.yaml"
_FIXTURES = _ENGINE_ROOT / "tests/fixtures/icon-consumers"
_COMPOSITION = (
    _ENGINE_ROOT / "tests/fixtures/composition/dotfiles/provisioning"
)
_APPS_FILE = _COMPOSITION / "apps.yaml"
_LIST_FILE = _COMPOSITION / "icon-consumers.yaml"
_CORPUS = _FIXTURES / "corpus/icons.yaml"
_APP_DECLARATIONS = {
    path.stem: path for path in (_FIXTURES / "apps").glob("*.yaml")
}
_EXPECTED_IDS = [
    "bar",
    "capture",
    "clipboard",
    "notifications",
    "wallpaper-selector",
    "wlogout",
]


def _run(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SCRIPT), *(str(arg) for arg in args)],
        capture_output=True,
        text=True,
        timeout=60,
    )


def _install(tmp_path: Path) -> Path:
    """A synthetic spine: the fixture app tags plus the deployed corpus."""
    install = tmp_path / "install"
    apps = yaml.safe_load(_APPS_FILE.read_text(encoding="utf-8"))["apps"]
    for entry in apps:
        unit = install / "apps" / entry["installDir"] / entry["tag"]
        unit.mkdir(parents=True)
        declaration = _APP_DECLARATIONS.get(entry["app"])
        if declaration is not None:
            shutil.copy(declaration, unit / "icon-consumers.yaml")
    corpus_dir = install / "icon-mappings"
    corpus_dir.mkdir(parents=True)
    shutil.copy(_CORPUS, corpus_dir / "icons.yaml")
    return install


def _compose(install: Path, *, output: Path | None = None) -> subprocess.CompletedProcess[str]:
    return _run(
        "compose",
        "--install-dir",
        install,
        "--apps-file",
        _APPS_FILE,
        "--list-file",
        _LIST_FILE,
        "--output-dir",
        output or install / "icon-consumers",
        "--corpus-file",
        install / "icon-mappings/icons.yaml",
    )


def _check(install: Path, *, output: Path | None = None) -> subprocess.CompletedProcess[str]:
    return _run(
        "check-consumers",
        "--install-dir",
        install,
        "--apps-file",
        _APPS_FILE,
        "--list-file",
        _LIST_FILE,
        "--output-dir",
        output or install / "icon-consumers",
        "--corpus-file",
        install / "icon-mappings/icons.yaml",
    )


def _projection_bytes(corpus_path: Path = _CORPUS) -> bytes:
    corpus = yaml.safe_load(corpus_path.read_text(encoding="utf-8"))
    return (json.dumps({"schemaVersion": 2, **corpus}, indent=2, sort_keys=True) + "\n").encode()


def _write_platform_manifest(install: Path) -> Path:
    unit = install / "ags-platform" / "v1.8.2"
    unit.mkdir(parents=True)
    manifest = unit / "icons.json"
    manifest.write_bytes(_projection_bytes())
    return manifest


# ── composition ─────────────────────────────────────────────────────────────


class TestCompose:
    def test_writes_one_file_per_declaration(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        files = sorted(path.stem for path in (install / "icon-consumers").glob("*.yaml"))
        assert files == _EXPECTED_IDS
        bar = yaml.safe_load(
            (install / "icon-consumers/bar.yaml").read_text(encoding="utf-8")
        )
        assert bar["version"] == 1
        assert bar["id"] == "bar"
        assert "battery" in bar["groups"]
        wlogout = yaml.safe_load(
            (install / "icon-consumers/wlogout.yaml").read_text(encoding="utf-8")
        )
        assert wlogout["id"] == "wlogout"
        assert wlogout["categories"][0]["surface"] == "wallpaper"

    def test_is_idempotent(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        first = _compose(install)
        assert first.returncode == 0, first.stdout + first.stderr
        assert "updated=6" in first.stdout
        second = _compose(install)
        assert second.returncode == 0, second.stdout + second.stderr
        assert "updated=0" in second.stdout

    def test_prunes_a_stale_consumer_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        stale = install / "icon-consumers/retired.yaml"
        stale.write_text("version: 1\n")
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert not stale.exists()


class TestConsumersGate:
    def test_passes_for_the_composed_directory(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        result = _check(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "PASS 6 consumer(s)" in result.stdout

    def test_rejects_an_extra_consumer_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/retired.yaml").write_text("version: 1\n")
        result = _check(install)
        assert result.returncode == 1
        assert "unexpected=['retired.yaml']" in result.stderr

    def test_rejects_a_missing_consumer_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/bar.yaml").unlink()
        result = _check(install)
        assert result.returncode == 1
        assert "missing=['bar.yaml']" in result.stderr

    def test_rejects_stale_composed_content(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        path = install / "icon-consumers/bar.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["categories"][0]["groups"].pop()
        path.write_text(yaml.safe_dump(data, sort_keys=False))
        result = _check(install)
        assert result.returncode == 1
        assert "does not match the declaration" in result.stderr

    def test_rejects_a_missing_composed_directory(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        result = _check(install)
        assert result.returncode == 1
        assert "is missing" in result.stderr


class TestDeclarationValidation:
    def _mutate_app(self, install: Path, app: str, mutate) -> None:
        entry = next(
            entry
            for entry in yaml.safe_load(_APPS_FILE.read_text(encoding="utf-8"))["apps"]
            if entry["app"] == app
        )
        path = (
            install
            / "apps"
            / entry["installDir"]
            / entry["tag"]
            / "icon-consumers.yaml"
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        mutate(data)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    def test_dangling_group_names_consumer_group_and_surface(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def add_missing(data: dict) -> None:
            data["groups"].append("no-such-group")
            data["categories"][0]["groups"].append("no-such-group")

        self._mutate_app(install, "bar", add_missing)
        result = _compose(install)
        assert result.returncode == 1
        message = result.stderr
        assert "consumer 'bar'" in message
        assert "no-such-group" in message
        assert "not in the corpus" in message

    def test_group_must_serve_the_category_surface(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def claim_dark_glass(data: dict) -> None:
            data["surfaces"] = ["wallpaper", "dark-glass"]
            data["groups"].append("wlogout")
            data["categories"].append(
                {
                    "label": "Wrong surface",
                    "context": "window",
                    "groups": ["wlogout"],
                }
            )

        self._mutate_app(install, "bar", claim_dark_glass)
        result = _compose(install)
        assert result.returncode == 1
        message = result.stderr
        assert "consumer 'bar'" in message
        assert "'wlogout'" in message
        assert "dark-glass" in message
        assert "does not serve surface" in message

    def test_declared_surfaces_must_equal_the_category_union(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def drop_surface(data: dict) -> None:
            data["surfaces"].remove("dark-glass")

        self._mutate_app(install, "bar", drop_surface)
        result = _compose(install)
        assert result.returncode == 1
        assert "declared surfaces" in result.stderr
        assert "must equal the union" in result.stderr

    def test_a_flat_group_must_be_claimed_by_a_category(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def unclaimed(data: dict) -> None:
            data["groups"].append("email-client")

        self._mutate_app(install, "bar", unclaimed)
        result = _compose(install)
        assert result.returncode == 1
        assert "no category paints them" in result.stderr
        assert "email-client" in result.stderr

    def test_duplicate_consumer_id_is_refused(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        list_data = yaml.safe_load(_LIST_FILE.read_text(encoding="utf-8"))
        list_data["consumers"].append(dict(list_data["consumers"][0]))
        duplicate = tmp_path / "icon-consumers.yaml"
        duplicate.write_text(yaml.safe_dump(list_data, sort_keys=False), encoding="utf-8")
        result = _run(
            "compose",
            "--install-dir",
            install,
            "--apps-file",
            _APPS_FILE,
            "--list-file",
            duplicate,
            "--output-dir",
            install / "icon-consumers",
            "--corpus-file",
            install / "icon-mappings/icons.yaml",
        )
        assert result.returncode == 1
        assert "consumer id 'wlogout' is declared twice" in result.stderr


# ── corpus projection ───────────────────────────────────────────────────────


def _check_projection(
    install: Path, manifest: Path, current: Path | None = None
) -> subprocess.CompletedProcess[str]:
    args: list[object] = [
        "check-projection",
        "--corpus-file",
        install / "icon-mappings/icons.yaml",
        "--platform-manifest",
        manifest,
        "--platform-tag",
        "v1.8.2",
        "--corpus-tag",
        "v1.4.1",
    ]
    if current is not None:
        args.extend(["--current-icons-dir", current])
    return _run(*args)


class TestProjection:
    def test_platform_manifest_is_the_exact_wire_projection(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        manifest = _write_platform_manifest(install)
        # Byte-for-byte proof: the file is exactly manifest_bytes(document).
        assert manifest.read_bytes() == _projection_bytes()
        result = _check_projection(install, manifest)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "PASS" in result.stdout

    def test_stale_projection_fails_naming_both_tags(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        manifest = _write_platform_manifest(install)
        manifest.write_bytes(b'{"schemaVersion": 2}\n')
        result = _check_projection(install, manifest)
        assert result.returncode == 1
        assert "ags-platform v1.8.2" in result.stderr
        assert "dotfiles-assets v1.4.1" in result.stderr
        assert "not the projection" in result.stderr

    def test_current_icons_manifest_must_match_when_the_layer_exists(
        self, tmp_path: Path
    ) -> None:
        install = _install(tmp_path)
        manifest = _write_platform_manifest(install)
        current = install / "current-icons"
        current.mkdir()
        (current / "icons.json").write_bytes(b'{"schemaVersion": 2}\n')
        result = _check_projection(install, manifest, current)
        assert result.returncode == 1
        assert "rendered icons layer is stale" in result.stderr

    def test_absent_current_icons_layer_is_skipped(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        manifest = _write_platform_manifest(install)
        result = _check_projection(install, manifest, install / "missing-icons")
        assert result.returncode == 0, result.stdout + result.stderr


# ── wlogout rendered-file gate ──────────────────────────────────────────────


class TestWlogoutRenderGate:
    def test_every_variant_output_must_exist(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        icons = install / "current-icons"
        icons.mkdir()
        corpus = yaml.safe_load(_CORPUS.read_text(encoding="utf-8"))
        outputs = [variant["output"] for variant in corpus["wlogout"]["variants"]]
        for output in outputs:
            (icons / output).write_text("<svg/>")
        result = _run(
            "check-wlogout",
            "--corpus-file",
            install / "icon-mappings/icons.yaml",
            "--icons-dir",
            icons,
            "--corpus-tag",
            "v1.4.1",
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert f"PASS ({len(outputs)} output(s)" in result.stdout

    def test_missing_output_fails_naming_the_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        icons = install / "current-icons"
        icons.mkdir()
        corpus = yaml.safe_load(_CORPUS.read_text(encoding="utf-8"))
        for variant in corpus["wlogout"]["variants"]:
            if variant["output"] != "lock.svg":
                (icons / variant["output"]).write_text("<svg/>")
        result = _run(
            "check-wlogout",
            "--corpus-file",
            install / "icon-mappings/icons.yaml",
            "--icons-dir",
            icons,
            "--corpus-tag",
            "v1.4.1",
        )
        assert result.returncode == 1
        assert "lock.svg" in result.stderr
        assert "dotfiles-assets v1.4.1" in result.stderr


# ── role / verify wiring ────────────────────────────────────────────────────


def _tasks(path: Path) -> list[dict[str, object]]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class TestRoleWiring:
    def test_role_is_declared_with_the_required_seams(self) -> None:
        assert (_ROLE / "tasks/main.yml").is_file()
        assert (_ROLE / "vars/main.yml").is_file()
        assert (_PLAYBOOK).is_file()
        tasks = _tasks(_ROLE / "tasks/main.yml")
        names = [str(task.get("name")) for task in tasks]
        assert any("Assert install_dir seam" in name for name in names)
        assert any("Assert manifests_dir seam" in name for name in names)
        compose = next(
            task for task in tasks if "Compose and validate icon-consumer" in str(task.get("name"))
        )
        argv = compose["ansible.builtin.command"]["argv"]
        assert compose.get("when") == "not ansible_check_mode"
        assert "icon_rules.py" in " ".join(str(part) for part in argv)
        assert "compose" in argv
        for flag in (
            "--install-dir",
            "--apps-file",
            "--list-file",
            "--output-dir",
            "--corpus-file",
        ):
            assert flag in argv

    def test_verify_calls_all_three_read_only_gates(self) -> None:
        text = (_VERIFY_ROLE / "tasks/main.yml").read_text(encoding="utf-8")
        assert "check-consumers" in text
        assert "check-projection" in text
        assert "check-wlogout" in text
        tasks = _tasks(_VERIFY_ROLE / "tasks/main.yml")
        by_name = {str(task.get("name")): task for task in tasks}
        for name in (
            "Re-validate the composed icon-consumer declarations",
            "Assert the deployed platform icons.json is the corpus projection",
            "Assert every wlogout group variant output was rendered into current/icons",
        ):
            assert by_name[name].get("when") == "not ansible_check_mode"

    def test_role_executes_and_is_idempotent(self, tmp_path: Path) -> None:
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed")
        install = _install(tmp_path)
        env = dict(os.environ)
        env["ANSIBLE_CONFIG"] = str(_ENGINE_ROOT / "ansible/ansible.cfg")
        command = [
            ansible_playbook,
            "-i",
            "localhost,",
            "-c",
            "local",
            str(_PLAYBOOK),
            "-e",
            f"install_dir={install}",
            "-e",
            f"manifests_dir={_COMPOSITION}",
        ]
        first = subprocess.run(command, capture_output=True, text=True, env=env, timeout=180)
        assert first.returncode == 0, first.stdout + first.stderr
        assert "changed=1" in first.stdout
        assert (install / "icon-consumers/wlogout.yaml").is_file()
        second = subprocess.run(command, capture_output=True, text=True, env=env, timeout=180)
        assert second.returncode == 0, second.stdout + second.stderr
        assert "changed=0" in second.stdout


class TestVerifyTasksExecute:
    """The verify task wiring, not just the script: argv + fail messages."""

    _NAMES = (
        "Re-validate the composed icon-consumer declarations",
        "Assert the composed icon-consumer set is exactly the derived declarations",
        "Assert the deployed platform icons.json is the corpus projection",
        "Assert the platform and live icons manifests match the corpus",
        "Assert every wlogout group variant output was rendered into current/icons",
        "Assert the wlogout stylesheet artifacts exist in the rendered icons layer",
    )

    def _run(self, tmp_path: Path, install: Path, icons: Path) -> subprocess.CompletedProcess[str]:
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed")
        tasks = _tasks(_VERIFY_ROLE / "tasks/main.yml")
        selected = [task for task in tasks if task.get("name") in self._NAMES]
        assert len(selected) == len(self._NAMES)
        unit = install / "ags-platform" / "v1.8.2"
        playbook = tmp_path / "verify-icons.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "name": "verify icon gates",
                        "hosts": "localhost",
                        "gather_facts": False,
                        "vars": {
                            "install_dir": str(install),
                            "verify_icon_rules_script": str(_SCRIPT),
                            "verify_icon_consumers_dir": str(install / "icon-consumers"),
                            "verify_icon_consumers_apps_file": str(_APPS_FILE),
                            "verify_icon_consumers_list_file": str(_LIST_FILE),
                            "verify_icon_corpus_file": str(
                                install / "icon-mappings/icons.yaml"
                            ),
                            "verify_ags_platform_unit_dir": str(unit),
                            "verify_ags_platform_version": "v1.8.2",
                            "verify_assets_pinned_tag": "v1.4.1",
                            "verify_icons_dir": str(icons),
                            "ansible_python_interpreter": sys.executable,
                        },
                        "tasks": selected,
                    }
                ],
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["ANSIBLE_CONFIG"] = str(_ENGINE_ROOT / "ansible/ansible.cfg")
        return subprocess.run(
            [
                ansible_playbook,
                "-i",
                "localhost,",
                "-c",
                "local",
                str(playbook),
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=180,
        )

    def _prepare(self, tmp_path: Path) -> tuple[Path, Path, Path]:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        corpus = yaml.safe_load(_CORPUS.read_text(encoding="utf-8"))
        unit = install / "ags-platform" / "v1.8.2"
        unit.mkdir(parents=True)
        manifest = unit / "icons.json"
        manifest.write_bytes(_projection_bytes())
        icons = install / "current-icons"
        icons.mkdir()
        (icons / "icons.json").write_bytes(_projection_bytes())
        for variant in corpus["wlogout"]["variants"]:
            (icons / variant["output"]).write_text("<svg/>")
        return install, manifest, icons

    def test_verify_icon_tasks_pass_on_the_composed_spine(self, tmp_path: Path) -> None:
        install, _, icons = self._prepare(tmp_path)
        result = self._run(tmp_path, install, icons)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "failed=0" in result.stdout

    def test_verify_projection_failure_names_the_tags(self, tmp_path: Path) -> None:
        install, manifest, icons = self._prepare(tmp_path)
        manifest.write_bytes(b'{"schemaVersion": 2}\n')
        result = self._run(tmp_path, install, icons)
        assert result.returncode != 0
        output = result.stdout + result.stderr
        assert "ags-platform v1.8.2" in output
        assert "dotfiles-assets v1.4.1" in output

