"""REQ-155/REQ-156: consumer-manifest projection + corpus projection gates.

Two failure classes are covered here:

* BUG-003 — the deployed `icons.json` drifts from the deployed corpus mapping.
  The wire artifact is `{"schemaVersion": 2, **groups}` serialised with
  `json.dumps(indent=2, sort_keys=True)` + a trailing newline (the runtime's
  `domain/icon_corpus.py`), so a hand-edited manifest fails.
* REQ-156 — an installed app's authored `icon-consumer.yaml` names a
  group/surface/variant the corpus does not serve, a code name the app's
  `consumer-registry.json` does not declare, or the projected directory is
  stale. The composing role and verify share ONE implementation
  (`files/icon_rules.py`).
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
_APP_MANIFESTS = {
    path.stem: path
    for path in sorted((_FIXTURES / "apps").glob("*.yaml"))
}
_APP_REGISTRIES = {
    path.name.removesuffix(".registry.json"): path
    for path in sorted((_FIXTURES / "apps").glob("*.registry.json"))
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


def _apps() -> list[dict[str, object]]:
    return list(yaml.safe_load(_APPS_FILE.read_text(encoding="utf-8"))["apps"])


def _unit(install: Path, app: str) -> Path:
    entry = next(entry for entry in _apps() if entry["app"] == app)
    return install / "apps" / str(entry["installDir"]) / str(entry["tag"])


def _install(tmp_path: Path) -> Path:
    """A synthetic spine: the fixture app tags plus the deployed corpus."""
    install = tmp_path / "install"
    for entry in _apps():
        unit = install / "apps" / str(entry["installDir"]) / str(entry["tag"])
        unit.mkdir(parents=True)
        app_id = str(entry["app"])
        manifest = _APP_MANIFESTS.get(app_id)
        if manifest is not None:
            shutil.copy(manifest, unit / "icon-consumer.yaml")
        registry = _APP_REGISTRIES.get(app_id)
        if registry is not None:
            shutil.copy(registry, unit / "consumer-registry.json")
    corpus_dir = install / "icon-mappings"
    corpus_dir.mkdir(parents=True)
    shutil.copy(_CORPUS, corpus_dir / "icons.yaml")
    return install


def _compose(
    install: Path,
    *,
    output: Path | None = None,
    list_file: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    return _run(
        "compose",
        "--install-dir",
        install,
        "--apps-file",
        _APPS_FILE,
        "--list-file",
        list_file or _LIST_FILE,
        "--output-dir",
        output or install / "icon-consumers",
        "--corpus-file",
        install / "icon-mappings/icons.yaml",
    )


def _check(
    install: Path,
    *,
    output: Path | None = None,
    list_file: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    return _run(
        "check-consumers",
        "--install-dir",
        install,
        "--apps-file",
        _APPS_FILE,
        "--list-file",
        list_file or _LIST_FILE,
        "--output-dir",
        output or install / "icon-consumers",
        "--corpus-file",
        install / "icon-mappings/icons.yaml",
    )


def _projection_bytes(corpus_path: Path = _CORPUS) -> bytes:
    corpus = yaml.safe_load(corpus_path.read_text(encoding="utf-8"))
    return (
        json.dumps({"schemaVersion": 2, **corpus}, indent=2, sort_keys=True) + "\n"
    ).encode()


def _write_platform_manifest(install: Path) -> Path:
    unit = install / "ags-platform" / "v1.9.2"
    unit.mkdir(parents=True)
    manifest = unit / "icons.json"
    manifest.write_bytes(_projection_bytes())
    return manifest


# ── composition ─────────────────────────────────────────────────────────────


class TestCompose:
    def test_writes_one_projection_per_consumer(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        dir_ = install / "icon-consumers"
        yaml_files = sorted(path.stem for path in dir_.glob("*.yaml"))
        json_files = sorted(path.stem for path in dir_.glob("*.json"))
        assert yaml_files == _EXPECTED_IDS
        assert json_files == _EXPECTED_IDS
        bar = yaml.safe_load((dir_ / "bar.yaml").read_text(encoding="utf-8"))
        bar_json = json.loads((dir_ / "bar.json").read_text(encoding="utf-8"))
        assert bar_json == bar
        assert [slot.get("spot") for slot in bar["slots"] if "spot" in slot] == [
            "network",
            "network",
        ]
        assert bar_json["slots"][2]["spot"] == "network"
        assert bar_json["slots"][3]["spot"] == "network"
        assert list(bar_json) == [
            "version",
            "id",
            "slots",
            "panels",
            "groups",
            "surfaces",
        ]
        assert (dir_ / "bar.json").read_text(encoding="utf-8").endswith("}\n")
        assert bar["version"] == 1
        assert bar["id"] == "bar"
        assert bar["slots"][0]["id"] == "bar-audio"
        assert bar["groups"] == sorted(
            {
                "battery",
                "bluetooth",
                "info",
                "media",
                "settings",
                "volume",
                "wifi",
            }
        )
        assert bar["surfaces"] == ["dark-glass", "wallpaper"]
        wlogout = yaml.safe_load(
            (dir_ / "wlogout.yaml").read_text(encoding="utf-8")
        )
        wlogout_json = json.loads(
            (dir_ / "wlogout.json").read_text(encoding="utf-8")
        )
        assert wlogout_json == wlogout
        assert list(wlogout_json) == [
            "version",
            "id",
            "slots",
            "panels",
            "scripts",
            "groups",
            "surfaces",
        ]
        assert wlogout["id"] == "wlogout"
        assert wlogout["slots"] == []
        assert wlogout["panels"] == []
        assert wlogout["groups"] == ["wlogout"]
        assert wlogout["surfaces"] == []
        assert [script["variant"] for script in wlogout["scripts"]] == [
            "hibernate",
            "lock",
            "logout",
            "reboot",
            "shutdown",
            "suspend",
        ]

    def test_is_idempotent(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        first = _compose(install)
        assert first.returncode == 0, first.stdout + first.stderr
        assert "updated=12" in first.stdout
        second = _compose(install)
        assert second.returncode == 0, second.stdout + second.stderr
        assert "updated=0" in second.stdout

    def test_prunes_a_stale_consumer_pair(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        stale_yaml = install / "icon-consumers/retired.yaml"
        stale_json = install / "icon-consumers/retired.json"
        stale_yaml.write_text("version: 1\n")
        stale_json.write_text("{}\n")
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert not stale_yaml.exists()
        assert not stale_json.exists()

    def test_reverts_a_bench_written_json(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        json_path = install / "icon-consumers/bar.json"
        original = json_path.read_text(encoding="utf-8")
        tampered = json.loads(original)
        tampered["id"] = "bench-edited"
        json_path.write_text(json.dumps(tampered, indent=2) + "\n", encoding="utf-8")
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "updated=1" in result.stdout
        assert json_path.read_text(encoding="utf-8") == original
        # The bench edit is gone and the recomposed pair still validates.
        assert _check(install).returncode == 0

    def test_derives_a_new_consumer_without_a_hand_list(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        icme = _unit(install, "icme")
        icme.mkdir(parents=True, exist_ok=True)
        (icme / "icon-consumer.yaml").write_text(
            "version: 1\n"
            "id: icme\n"
            "slots:\n"
            "  - {id: icme-color, group: ui, surface: solid, variant: color}\n"
            "panels: []\n",
            encoding="utf-8",
        )
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert (install / "icon-consumers/icme.yaml").is_file()
        assert (install / "icon-consumers/icme.json").is_file()
        assert "icme" in result.stdout


class TestConsumersGate:
    def test_passes_for_the_projected_directory(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        result = _check(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "PASS 6 consumer manifest(s)" in result.stdout

    def test_rejects_an_extra_consumer_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/retired.yaml").write_text("version: 1\n")
        result = _check(install)
        assert result.returncode == 1
        assert "unexpected=['retired.yaml']" in result.stderr

    def test_rejects_an_extra_json_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/retired.json").write_text("{}\n")
        result = _check(install)
        assert result.returncode == 1
        assert "unexpected=['retired.json']" in result.stderr

    def test_rejects_a_missing_yaml_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/bar.yaml").unlink()
        result = _check(install)
        assert result.returncode == 1
        assert "missing=['bar.yaml']" in result.stderr

    def test_rejects_a_missing_json_file(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/bar.json").unlink()
        result = _check(install)
        assert result.returncode == 1
        assert "missing=['bar.json']" in result.stderr

    def test_rejects_invalid_json(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        (install / "icon-consumers/bar.json").write_text("{not json\n")
        result = _check(install)
        assert result.returncode == 1
        assert "cannot parse" in result.stderr
        assert "bar.json" in result.stderr

    def test_rejects_a_divergent_json(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        path = install / "icon-consumers/bar.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["id"] = "bench-edited"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        result = _check(install)
        assert result.returncode == 1
        assert "does not match" in result.stderr
        assert "bar.json" in result.stderr

    def test_rejects_stale_projection_content(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        yaml_path = install / "icon-consumers/bar.yaml"
        json_path = install / "icon-consumers/bar.json"
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        data["slots"][0]["state"] = "tamperedStateKey"
        yaml_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        json_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        result = _check(install)
        assert result.returncode == 1
        assert "does not match the manifest" in result.stderr

    def test_rejects_stale_derived_references(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        assert _compose(install).returncode == 0
        yaml_path = install / "icon-consumers/bar.yaml"
        json_path = install / "icon-consumers/bar.json"
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        data["groups"] = ["not-the-derived-set"]
        yaml_path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        json_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        result = _check(install)
        assert result.returncode == 1
        assert "stale derived references" in result.stderr

    def test_rejects_a_missing_projected_directory(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        result = _check(install)
        assert result.returncode == 1
        assert "is missing" in result.stderr


# ── manifest + registry validation ──────────────────────────────────────────


class TestManifestValidation:
    def _mutate_app(self, install: Path, app: str, mutate) -> None:
        path = _unit(install, app) / "icon-consumer.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        mutate(data)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    def test_dangling_group_names_consumer_slot_and_group(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def add_missing(data: dict) -> None:
            data["slots"][2]["group"] = "no-such-group"

        self._mutate_app(install, "bar", add_missing)
        result = _compose(install)
        assert result.returncode == 1
        message = result.stderr
        assert "consumer 'bar'" in message
        assert "slot 'bar-wifi'" in message
        assert "no-such-group" in message
        assert "not in the corpus" in message

    def test_wrong_surface_names_the_group_and_served_surfaces(
        self, tmp_path: Path
    ) -> None:
        install = _install(tmp_path)

        def wrong_surface(data: dict) -> None:
            data["slots"][1]["surface"] = "solid"

        self._mutate_app(install, "bar", wrong_surface)
        result = _compose(install)
        assert result.returncode == 1
        message = result.stderr
        assert "consumer 'bar'" in message
        assert "battery" in message
        assert "solid" in message
        assert "does not serve" in message or "but the group serves" in message

    def test_a_style_must_be_declared_by_the_group(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def bad_style(data: dict) -> None:
            data["slots"][3]["style"] = "no-such-style"

        self._mutate_app(install, "bar", bad_style)
        result = _compose(install)
        assert result.returncode == 1
        assert "consumer 'bar'" in result.stderr
        assert "no-such-style" in result.stderr

    def test_missing_registry_fails_naming_the_consumer(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        (_unit(install, "bar") / "consumer-registry.json").unlink()
        result = _compose(install)
        assert result.returncode == 1
        assert "consumer 'bar'" in result.stderr
        assert "no consumer-registry.json" in result.stderr

    def test_an_unregistered_code_name_fails(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def rename(data: dict) -> None:
            data["panels"][0]["elements"][2]["action"] = "openNoSuchSettings"

        self._mutate_app(install, "bar", rename)
        result = _compose(install)
        assert result.returncode == 1
        assert "openNoSuchSettings" in result.stderr
        assert "consumer-registry.json" in result.stderr
        assert "does not declare" in result.stderr

    def test_missing_script_variant_fails(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        list_data = yaml.safe_load(_LIST_FILE.read_text(encoding="utf-8"))
        list_data["consumers"][0]["scripts"][0]["variant"] = "no-such-variant"
        list_file = tmp_path / "icon-consumers.yaml"
        list_file.write_text(yaml.safe_dump(list_data, sort_keys=False), encoding="utf-8")
        result = _compose(install, list_file=list_file)
        assert result.returncode == 1
        assert "consumer 'wlogout'" in result.stderr
        assert "no-such-variant" in result.stderr
        assert "does not draw" in result.stderr

    def test_non_ags_consumer_cannot_declare_panels(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        list_data = yaml.safe_load(_LIST_FILE.read_text(encoding="utf-8"))
        list_data["consumers"][0]["panels"] = [
            {"id": "p", "label": "P", "trigger": {"slot": "s", "open": "o"}, "elements": []}
        ]
        list_file = tmp_path / "icon-consumers.yaml"
        list_file.write_text(yaml.safe_dump(list_data, sort_keys=False), encoding="utf-8")
        result = _compose(install, list_file=list_file)
        assert result.returncode == 1
        assert "non-AGS consumer" in result.stderr
        assert "no slots/panels" in result.stderr

    def test_duplicate_ids_are_refused(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def duplicate(data: dict) -> None:
            data["panels"][0]["elements"].append(
                {"kind": "button", "id": "bar-audio", "text": "dup"}
            )

        self._mutate_app(install, "bar", duplicate)
        result = _compose(install)
        assert result.returncode == 1
        assert "declared more than once" in result.stderr
        assert "bar-audio" in result.stderr

    def test_trigger_must_resolve(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def bad_trigger(data: dict) -> None:
            data["panels"][0]["trigger"]["slot"] = "no-such-slot"

        self._mutate_app(install, "bar", bad_trigger)
        result = _compose(install)
        assert result.returncode == 1
        assert "trigger names" in result.stderr
        assert "no-such-slot" in result.stderr

    def test_panel_parent_must_resolve(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def bad_parent(data: dict) -> None:
            data["panels"][1]["parent"] = "no-such-panel"

        self._mutate_app(install, "bar", bad_parent)
        result = _compose(install)
        assert result.returncode == 1
        assert "parent" in result.stderr
        assert "no-such-panel" in result.stderr

    @pytest.mark.parametrize("spot", ["", 7])
    def test_slot_spot_must_be_a_non_empty_string(
        self, tmp_path: Path, spot: object
    ) -> None:
        install = _install(tmp_path)

        def bad_spot(data: dict) -> None:
            data["slots"][2]["spot"] = spot

        self._mutate_app(install, "bar", bad_spot)
        result = _compose(install)
        assert result.returncode == 1
        message = result.stderr
        assert "consumer 'bar'" in message
        assert "slot 'bar-wifi'" in message
        assert "spot" in message

    def test_a_slot_needs_exactly_one_of_state_or_variant(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def both(data: dict) -> None:
            data["slots"][0]["variant"] = "max"

        self._mutate_app(install, "bar", both)
        result = _compose(install)
        assert result.returncode == 1
        assert "exactly one of 'state'" in result.stderr

    def test_unknown_keys_are_refused(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def unknown(data: dict) -> None:
            data["categories"] = []

        self._mutate_app(install, "bar", unknown)
        result = _compose(install)
        assert result.returncode == 1
        assert "unknown key" in result.stderr
        assert "categories" in result.stderr

    def test_malformed_manifest_fails_naming_the_path(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        path = _unit(install, "bar") / "icon-consumer.yaml"
        path.write_text("version: [unterminated\n", encoding="utf-8")
        result = _compose(install)
        assert result.returncode == 1
        assert "cannot parse" in result.stderr
        assert "icon-consumer.yaml" in result.stderr

    def test_manifest_id_must_equal_the_app_id(self, tmp_path: Path) -> None:
        install = _install(tmp_path)

        def rename(data: dict) -> None:
            data["id"] = "not-bar"

        self._mutate_app(install, "bar", rename)
        result = _compose(install)
        assert result.returncode == 1
        assert "does not equal the app id 'bar'" in result.stderr

    def test_duplicate_consumer_id_across_sources_is_refused(
        self, tmp_path: Path
    ) -> None:
        install = _install(tmp_path)
        list_data = yaml.safe_load(_LIST_FILE.read_text(encoding="utf-8"))
        list_data["consumers"].append({"id": "bar"})
        list_file = tmp_path / "icon-consumers.yaml"
        list_file.write_text(yaml.safe_dump(list_data, sort_keys=False), encoding="utf-8")
        result = _compose(install, list_file=list_file)
        assert result.returncode == 1
        assert "consumer id 'bar' is declared twice" in result.stderr


class TestLegacyDeclarations:
    def test_a_legacy_file_is_ignored_with_a_notice(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        legacy = _unit(install, "bar") / "icon-consumers.yaml"
        legacy.write_text(
            "version: 1\nid: bar\nsurfaces: [wallpaper]\ngroups: [battery]\n"
            "categories:\n  - {label: x, context: bar, groups: [battery]}\n",
            encoding="utf-8",
        )
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "retired icon-consumers.yaml" in result.stdout
        assert "ignored" in result.stdout
        assert (install / "icon-consumers/bar.yaml").is_file()
        assert (install / "icon-consumers/bar.json").is_file()

    def test_a_legacy_only_app_contributes_no_consumer(self, tmp_path: Path) -> None:
        install = _install(tmp_path)
        unit = _unit(install, "bar")
        (unit / "icon-consumer.yaml").unlink()
        (unit / "consumer-registry.json").unlink()
        (unit / "icon-consumers.yaml").write_text(
            "version: 1\nid: bar\nsurfaces: [wallpaper]\ngroups: [battery]\n"
            "categories:\n  - {label: x, context: bar, groups: [battery]}\n",
            encoding="utf-8",
        )
        result = _compose(install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "ignored" in result.stdout
        assert not (install / "icon-consumers/bar.yaml").exists()
        assert not (install / "icon-consumers/bar.json").exists()
        assert "bar" not in result.stdout.split(": ")[-1]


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
        "v1.9.2",
        "--corpus-tag",
        "v1.5.0",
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
        assert "ags-platform v1.9.2" in result.stderr
        assert "dotfiles-assets v1.5.0" in result.stderr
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
            "v1.5.0",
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
            "v1.5.0",
        )
        assert result.returncode == 1
        assert "lock.svg" in result.stderr
        assert "dotfiles-assets v1.5.0" in result.stderr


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
            task
            for task in tasks
            if "Compose and validate the per-consumer icon manifests" in str(
                task.get("name")
            )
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
            "Re-validate the projected icon-consumer manifests",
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
        assert (install / "icon-consumers/wlogout.json").is_file()
        assert (install / "icon-consumers/bar.yaml").is_file()
        assert (install / "icon-consumers/bar.json").is_file()
        second = subprocess.run(command, capture_output=True, text=True, env=env, timeout=180)
        assert second.returncode == 0, second.stdout + second.stderr
        assert "changed=0" in second.stdout


class TestVerifyTasksExecute:
    """The verify task wiring, not just the script: argv + fail messages."""

    _NAMES = (
        "Re-validate the projected icon-consumer manifests",
        "Assert the projected icon-consumer set is exactly the derived manifests",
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
        unit = install / "ags-platform" / "v1.9.2"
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
                            "verify_ags_platform_version": "v1.9.2",
                            "verify_assets_pinned_tag": "v1.5.0",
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
        unit = install / "ags-platform" / "v1.9.2"
        unit.mkdir(parents=True)
        manifest = unit / "icons.json"
        manifest.write_bytes(_projection_bytes())
        icons = install / "current-icons"
        icons.mkdir()
        (icons / "icons.json").write_bytes(_projection_bytes())
        for variant in corpus["wlogout"]["variants"]:
            (icons / variant["output"]).write_text("<svg/>")
        return install, manifest, icons

    def test_verify_icon_tasks_pass_on_the_projected_spine(self, tmp_path: Path) -> None:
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
        assert "ags-platform v1.9.2" in output
        assert "dotfiles-assets v1.5.0" in output
