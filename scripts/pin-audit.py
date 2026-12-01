#!/usr/bin/env python3
"""Pin-only preflight: every engine mirror must match the composition fixture.

This is deliberately narrow: it catches stale asset/contract/platform tags in
role vars and the fixture tuple before a pin-only release enters the (much more
expensive) full gates. It does not replace the full gates for behavior changes.

Skin consumer coverage is structural, not a schema validator, and the CSS
target inventory is DERIVED, never listed: app targets come from the ONE
composition app list (`configDir` -> `<configDir>.gtk.css.j2`) and non-app
targets from the skin class's `skins/schema.json` `frozen.non_app_targets`.
This audit therefore proves the engine still DERIVES (no literal target list
crept back into the verify vars) and that the class-declared artifacts and
manifests are exact. The deployed set equality (no extras, none missing) is
verify's job, where the deployed apps.yaml + schema are available.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]

# Released dotfiles-assets skin plane. The manifest and artifact sets are class
# data, so they stay explicit (a missing/extra name is drift). The CSS TARGET
# set is NOT listed: it is derived from the app list + the skin class, and this
# audit checks that the engine derives instead of enumerating.
EXPECTED_SKIN_MANIFEST_NAMES = (
    "glass",
    "flat",
    "paper",
    "terminal",
    "terminal-host",
)
EXPECTED_SKIN_ARTIFACT_FILES = ("rofi.rasi.j2", "kitty.conf.j2")


def _fixture(root: Path) -> Path:
    return root / "tests/fixtures/composition/dotfiles/provisioning"


def _load(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _role_vars(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    found: list[tuple[Path, dict[str, Any]]] = []
    for path in sorted((root / "ansible/roles").glob("*/vars/main.yml")):
        data = _load(path)
        if isinstance(data, dict):
            found.append((path, data))
    return found


def _verify_vars(root: Path) -> dict[str, Any]:
    data = _load(root / "ansible/roles/verify/vars/main.yml")
    if not isinstance(data, dict):
        raise SystemExit("ansible/roles/verify/vars/main.yml must be a mapping")
    return data


def _skin_plane_errors(root: Path) -> list[str]:
    """Check the released manifest names and consumer-target set exactly.

    This intentionally checks names only. The deployed skin payload is
    validated by `verify`; a pin audit must stay cheap and structural.
    """
    verify_vars = _verify_vars(root)
    errors: list[str] = []

    manifest_names = [
        str(name) for name in verify_vars.get("verify_skins_manifest_names", [])
    ]
    expected_manifests = list(EXPECTED_SKIN_MANIFEST_NAMES)
    if len(manifest_names) != len(expected_manifests) or set(manifest_names) != set(
        expected_manifests
    ):
        errors.append(
            "verify_skins_manifest_names="
            f"{manifest_names!r}, expected exactly {expected_manifests!r} "
            "(glass, flat, paper, terminal, terminal-host)"
        )

    # The CSS target set must be DERIVED, never a literal list. A list here (or
    # any list value holding a `<configDir>.gtk.css.j2` name) means the engine
    # has re-acquired a second inventory of the app list.
    def _literal_target_lists() -> list[str]:
        offenders: list[str] = []
        for key, value in verify_vars.items():
            if isinstance(value, list) and any(
                str(item).endswith(".gtk.css.j2") for item in value
            ):
                offenders.append(str(key))
        return sorted(offenders)

    target_expr = str(verify_vars.get("verify_skins_template_files", ""))
    app_expr = str(verify_vars.get("verify_skins_app_target_names", ""))
    non_app_expr = str(verify_vars.get("verify_skins_non_app_targets", ""))
    if not target_expr.strip().startswith("{{"):
        errors.append(
            "verify_skins_template_files must be a derived Jinja expression, "
            "not a literal list: app targets come from apps.yaml configDir and "
            "non-app targets from skins/schema.json frozen.non_app_targets"
        )
    if "verify_skins_target_names" not in target_expr or ".gtk.css.j2" not in (
        target_expr
    ):
        errors.append(
            "verify_skins_template_files must map verify_skins_target_names "
            "with the one `<name>.gtk.css.j2` rule (found "
            f"{target_expr.strip()!r})"
        )
    if (
        "verify_ags_apps_document" not in app_expr
        or "configDir" not in app_expr
    ):
        errors.append(
            "verify_skins_app_target_names must derive every app's configDir "
            f"from the app list (found {app_expr.strip()!r})"
        )
    if "non_app_targets" not in non_app_expr:
        errors.append(
            "verify_skins_non_app_targets must read frozen.non_app_targets "
            "from the deployed skin schema, not name-match consumers (found "
            f"{non_app_expr.strip()!r})"
        )
    offenders = _literal_target_lists()
    if offenders:
        errors.append(
            "verify vars still hold a hand-written CSS target list: "
            f"{offenders}; the app list is the only inventory"
        )

    artifact_files = [
        str(name) for name in verify_vars.get("verify_skins_artifact_files", [])
    ]
    expected_artifacts = list(EXPECTED_SKIN_ARTIFACT_FILES)
    if len(artifact_files) != len(expected_artifacts) or set(artifact_files) != set(
        expected_artifacts
    ):
        errors.append(
            "verify_skins_artifact_files="
            f"{artifact_files!r}, expected exactly the released non-CSS artifacts "
            f"{expected_artifacts!r}"
        )

    return errors


def audit(root: Path = ROOT) -> tuple[list[str], dict[str, str | int]]:
    fixture = _fixture(root)
    assets = _load(fixture / "assets.yaml")
    tuple_data = _load(fixture / "program-tuple.yaml")
    apps = _load(fixture / "apps.yaml")
    assets_tag = str(assets["assets"]["tag"])
    contracts_tag = str(tuple_data["contracts"])
    platform_tag = str(tuple_data["ags-platform"])
    errors: list[str] = []
    if str(tuple_data["dotfiles-assets"]) != assets_tag:
        errors.append(
            "program-tuple dotfiles-assets="
            f"{tuple_data['dotfiles-assets']!r}, expected {assets_tag!r}"
        )

    for path, data in _role_vars(root):
        rel = path.relative_to(root)
        for key, value in data.items():
            if not isinstance(value, str):
                continue
            if key.endswith("_assets_pinned_tag") and value != assets_tag:
                errors.append(f"{rel}: {key}={value!r}, expected {assets_tag!r}")
            if key in {
                "verify_generation_contract_tag",
                "verify_skins_expected_contract_tag",
            } and value != contracts_tag:
                errors.append(f"{rel}: {key}={value!r}, expected {contracts_tag!r}")
            if key == "ags_platform_version" and value != platform_tag:
                errors.append(f"{rel}: {key}={value!r}, expected {platform_tag!r}")

    # The all-standalone fixture is the canonical final app inventory.
    expected_app_tags = {
        "bar": "v0.7.1",
        "notifications": "v0.5.3",
        "capture": "v0.7.4",
        "clipboard": "v0.7.5",
        "wallpaper-selector": "v0.6.30",
        "icme": "v0.16.0",
        "btop-theme-studio": "v0.5.2",
    }
    fixture_apps = _load(
        root / "tests/fixtures/ags-apps/app-list/all-standalone.apps.yaml"
    )
    by_app = {str(item["app"]): str(item["tag"]) for item in fixture_apps["apps"]}
    if by_app != expected_app_tags:
        errors.append(
            "all-standalone fixture app tags differ: "
            f"got {by_app!r}, expected {expected_app_tags!r}"
        )
    if apps.get("apps") is None:
        errors.append(f"{fixture / 'apps.yaml'}: missing apps list")
    else:
        composition_apps = {
            str(item["app"]): str(item["tag"]) for item in apps["apps"]
        }
        if composition_apps != expected_app_tags:
            errors.append(
                "composition fixture app tags differ: "
                f"got {composition_apps!r}, expected {expected_app_tags!r}"
            )

    errors.extend(_skin_plane_errors(root))

    summary: dict[str, str | int] = {
        "assets": assets_tag,
        "contracts": contracts_tag,
        "platform": platform_tag,
        "apps": len(expected_app_tags),
        "skins": len(EXPECTED_SKIN_MANIFEST_NAMES),
        "targets": "derived",
        "artifacts": len(EXPECTED_SKIN_ARTIFACT_FILES),
    }
    return errors, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(ROOT),
        help="repo root to audit (defaults to this script's checkout)",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    errors, summary = audit(root)
    if errors:
        print("pin-audit: FAIL", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print(
        "pin-audit: PASS "
        f"(assets={summary['assets']}, contracts={summary['contracts']}, "
        f"platform={summary['platform']}, apps={summary['apps']}, "
        f"skins={summary['skins']}, targets={summary['targets']}, "
        f"artifacts={summary['artifacts']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
