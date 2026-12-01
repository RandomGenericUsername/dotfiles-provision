"""Regression tests for the structural pin audit (`scripts/pin-audit.py`).

The audit is intentionally narrower than `verify`: it must fail fast on pin or
skin-inventory drift before a pin-only release runs the full gates. These tests
use a minimal temp repo root so a missing/extra skin manifest or consumer target
can be proven without touching the checkout.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

_ENGINE_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _ENGINE_ROOT / "scripts" / "pin-audit.py"


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
        timeout=60,
    )


def _minimal_root(tmp_path: Path) -> Path:
    """Copy only the inputs the structural audit reads."""
    root = tmp_path / "repo"
    fixtures = (
        "tests/fixtures/composition/dotfiles/provisioning/assets.yaml",
        "tests/fixtures/composition/dotfiles/provisioning/program-tuple.yaml",
        "tests/fixtures/composition/dotfiles/provisioning/apps.yaml",
        "tests/fixtures/ags-apps/app-list/all-standalone.apps.yaml",
        "ansible/roles/verify/vars/main.yml",
    )
    for relative in fixtures:
        source = _ENGINE_ROOT / relative
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return root


def _edit_verify_list(root: Path, key: str, mutate) -> None:
    path = root / "ansible/roles/verify/vars/main.yml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    mutate(data[key])
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _set_verify_var(root: Path, key: str, value: object) -> None:
    path = root / "ansible/roles/verify/vars/main.yml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    data[key] = value
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_repository_pin_audit_passes() -> None:
    result = _run(_ENGINE_ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "pin-audit: PASS" in result.stdout
    assert "skins=5" in result.stdout
    assert "targets=derived" in result.stdout
    assert "artifacts=2" in result.stdout


def test_missing_terminal_host_manifest_fails(tmp_path: Path) -> None:
    root = _minimal_root(tmp_path)
    _edit_verify_list(
        root,
        "verify_skins_manifest_names",
        lambda names: names.remove("terminal-host"),
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_manifest_names" in result.stderr
    assert "terminal-host" in result.stderr


def test_extra_skin_manifest_fails(tmp_path: Path) -> None:
    root = _minimal_root(tmp_path)
    _edit_verify_list(
        root,
        "verify_skins_manifest_names",
        lambda names: names.append("legacy"),
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_manifest_names" in result.stderr


def test_literal_css_target_list_fails(tmp_path: Path) -> None:
    """A hand-written ten-name list must fail: the app list owns the inventory."""
    root = _minimal_root(tmp_path)
    _set_verify_var(
        root,
        "verify_skins_template_files",
        ["ags.gtk.css.j2", "gtk3.gtk.css.j2", "gtk4.gtk.css.j2"],
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_template_files" in result.stderr
    assert "derived" in result.stderr


def test_app_targets_without_the_app_list_derivation_fail(tmp_path: Path) -> None:
    """Listing app targets instead of deriving `configDir` from apps.yaml fails."""
    root = _minimal_root(tmp_path)
    _set_verify_var(
        root,
        "verify_skins_app_target_names",
        ["ags", "ags-clipboard"],
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_app_target_names" in result.stderr
    assert "configDir" in result.stderr


def test_non_app_targets_without_the_skin_class_fail(tmp_path: Path) -> None:
    """Name-matching the class's non-app targets instead of reading
    frozen.non_app_targets fails."""
    root = _minimal_root(tmp_path)
    _set_verify_var(
        root,
        "verify_skins_non_app_targets",
        ["gtk3", "gtk4", "wlogout"],
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_non_app_targets" in result.stderr
    assert "non_app_targets" in result.stderr


@pytest.mark.parametrize("artifact", ["rofi.rasi.j2", "kitty.conf.j2"])
def test_missing_skin_artifact_fails(tmp_path: Path, artifact: str) -> None:
    root = _minimal_root(tmp_path)
    _edit_verify_list(
        root,
        "verify_skins_artifact_files",
        lambda files: files.remove(artifact),
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_artifact_files" in result.stderr
    assert artifact in result.stderr


def test_extra_css_target_in_any_var_fails(tmp_path: Path) -> None:
    """A stray list of CSS target names anywhere in the role vars is the same
    second inventory, so the audit fails naming that var."""
    root = _minimal_root(tmp_path)
    _set_verify_var(
        root,
        "verify_skins_retired_targets",
        ["ags-retired.gtk.css.j2"],
    )
    result = _run(root)
    assert result.returncode == 1
    assert "hand-written CSS target list" in result.stderr
    assert "verify_skins_retired_targets" in result.stderr


def test_extra_skin_artifact_fails(tmp_path: Path) -> None:
    root = _minimal_root(tmp_path)
    _edit_verify_list(
        root,
        "verify_skins_artifact_files",
        lambda files: files.append("btop.conf.j2"),
    )
    result = _run(root)
    assert result.returncode == 1
    assert "verify_skins_artifact_files" in result.stderr


def test_composition_fixture_app_tag_divergence_fails(tmp_path: Path) -> None:
    """A fixture app-tag bump on one side only is the half state pin-audit exists
    for: the composition fixture and the all-standalone inventory must agree."""
    root = _minimal_root(tmp_path)
    path = root / "tests/fixtures/composition/dotfiles/provisioning/apps.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["apps"][0]["tag"] = "v0.0.0"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    result = _run(root)
    assert result.returncode == 1
    assert "composition fixture app tags differ" in result.stderr
    assert "v0.0.0" in result.stderr


def test_asset_pin_mirror_divergence_fails(tmp_path: Path) -> None:
    """A role pin that no longer mirrors the composition's assets tag fails."""
    root = _minimal_root(tmp_path)
    path = root / "ansible/roles/verify/vars/main.yml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["verify_assets_pinned_tag"] = "v0.0.0"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    result = _run(root)
    assert result.returncode == 1
    assert "verify_assets_pinned_tag" in result.stderr
    assert "v0.0.0" in result.stderr

