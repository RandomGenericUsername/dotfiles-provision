from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.support import cli_tool_tags, composition_root, manifests_dir, render_pin

pytestmark = pytest.mark.slow  # real ansible tasks; measured >10s (REQ-055)


def _find_ansible_dir() -> Path:
    """Locate the real ansible scaffold dir by walking up from this test file.

    Mirrors ``test_settings_role.py`` / ``test_config_copies_role.py``:
    anchored on ``pyproject.toml`` so the sibling project's ``ansible/`` tree
    in a shared workspace is never matched.
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "ansible" / "inventory" / "localhost.yaml"
        if candidate.is_file() and (parent / "pyproject.toml").is_file():
            return parent / "ansible"
    raise FileNotFoundError(
        "src/provisioning/ansible/ not found walking up from the test file; "
        "AC 1-3 real-scaffold coverage requires the authored role"
    )


_ANSIBLE_DIR = _find_ansible_dir()
_ROLES_DIR = _ANSIBLE_DIR / "roles" / "verify"
_REPO_ROOT = composition_root()
_MANIFEST_PATH = _REPO_ROOT / "dotfiles" / "provisioning" / "config-copies.yaml"

_TASK_KEYWORDS = {
    "name",
    "when",
    "become",
    "become_user",
    "become_method",
    "become_flags",
    "args",
    "register",
    "changed_when",
    "failed_when",
    "creates",
    "vars",
    "loop",
    "until",
    "retries",
    "delay",
    "tags",
    "environment",
    "ignore_errors",
    "notify",
    "check_mode",
    "block",
    "rescue",
    "always",
    "delegate_to",
    "run_once",
    "no_log",
    "include_tasks",
    "import_tasks",
    "include_role",
    "meta",
}

# Trim lock (review finding 2026-08-12): detect hardcoded absolute paths even
# when they are quoted (`"/home/user/x"`) or glued after a Jinja expression
# (`}}/home/user/generated`). A fragment is hardcoded unless a seam var
# (install_dir / verify_xdg_config_home / ansible_facts.env) appears within 80
# chars before it.
_ABSOLUTE_PATH_RE = re.compile(r"(?<![\w.])/(?:[A-Za-z0-9._~/-]+)")


def _hardcoded_absolute_path(text: str, seam_vars: tuple[str, ...]) -> str | None:
    """Return the first absolute-path fragment in ``text`` not derived from a
    seam var, or None if every `/` path is seam-derived (trim lock)."""
    for match in _ABSOLUTE_PATH_RE.finditer(text):
        window = text[max(0, match.start() - 80) : match.start()]
        if any(var in window for var in seam_vars):
            continue
        return match.group(0)
    return None


def _load_tasks() -> list[dict[str, object]]:
    data = yaml.safe_load((_ROLES_DIR / "tasks" / "main.yml").read_text())
    assert isinstance(data, list)
    return data


def _module_key(task: dict[str, object]) -> str | None:
    """Return the module FQCN key for a task, or None for bare-key tasks."""
    for key in task:
        if key not in _TASK_KEYWORDS and key != "with_items":
            return key
    return None


def _module(task: dict[str, object]) -> dict[str, object]:
    """Return the module body as a dict for a task. String-valued modules
    (free-form `command`/`shell` tasks) yield an empty dict — use
    ``_module_text`` for those."""
    module = task.get(_module_key(task) or "", {})
    if isinstance(module, str):
        return {}
    assert isinstance(module, dict)
    return module


def _module_text(task: dict[str, object]) -> str:
    """Return the module body as text for free-form tasks (string-valued
    modules). For argv-form `command` tasks, join the argv list with spaces so
    `command -v` / `itr list ...` style assertions read naturally."""
    module = task.get(_module_key(task) or "", {})
    if isinstance(module, str):
        return module
    assert isinstance(module, dict)
    if "argv" in module:
        return " ".join(str(part) for part in module["argv"])
    return " ".join(str(value) for value in module.values())


def _creates_value(task: dict[str, object]) -> object | None:
    """Return the ``creates`` value whether declared top-level, in args, or
    inside the module body."""
    direct = task.get("creates")
    if direct is not None:
        return direct
    for container in (task.get("args"), _module(task)):
        if isinstance(container, dict) and container.get("creates") is not None:
            return container.get("creates")
    return None


def _vars() -> Any:
    data = yaml.safe_load((_ROLES_DIR / "vars" / "main.yml").read_text())
    assert isinstance(data, dict)
    return data


def _tasks_with_module(module: str) -> list[dict[str, object]]:
    return [task for task in _load_tasks() if _module_key(task) == module]


def _assert_tasks() -> list[dict[str, object]]:
    return _tasks_with_module("ansible.builtin.assert")


def _stat_tasks() -> list[dict[str, object]]:
    return _tasks_with_module("ansible.builtin.stat")


def _shell_tasks() -> list[dict[str, object]]:
    return _tasks_with_module("ansible.builtin.shell")


def _command_tasks() -> list[dict[str, object]]:
    return _tasks_with_module("ansible.builtin.command")


# Every host-state PROBE module. Both are documented check_mode: support:
# PARTIAL, and ansible-core short-circuits both under --check while FABRICATING
# rc: 0 — so both must declare `when: not ansible_check_mode` rather than
# inherit it. Widening this tuple is the durable fix for the gate invariant:
# an invariant that only iterates `command` cannot see an ungated `shell`
# probe, which is exactly how the four pacman -Q / command -v probes stayed
# ungated through the command-only gate (harden-verify-probes-and-manifest).
_PROBE_MODULES = ("ansible.builtin.command", "ansible.builtin.shell")


def _probe_tasks() -> list[dict[str, object]]:
    """Every `command`/`shell` host-state probe in the role, in file order."""
    return [task for task in _load_tasks() if _module_key(task) in _PROBE_MODULES]


def _ungated_probe_problems(tasks: list[dict[str, object]]) -> list[str]:
    """Probe tasks in ``tasks`` that do not declare the check gate.

    Split out from the test so the negative case can feed it a synthetic
    ungated `shell` task — a defect detector nobody proved fires on the module
    it widened to is a comment.

    A task may carry extra conditions in a list; the gate clause itself must be
    present verbatim (a compound string is not accepted, so a typo like
    ``not ansible_check_mode or …`` cannot masquerade as the gate).
    """

    def gated(task: dict[str, object]) -> bool:
        when = task.get("when")
        clauses = when if isinstance(when, list) else [when]
        return "not ansible_check_mode" in clauses

    return [
        f"{_module_key(task)} {task.get('name')!r}"
        for task in tasks
        if _module_key(task) in _PROBE_MODULES and not gated(task)
    ]


def _sibling_vars(role: str) -> Any:
    data = yaml.safe_load((_ANSIBLE_DIR / "roles" / role / "vars" / "main.yml").read_text())
    assert isinstance(data, dict)
    return data


# S5 (AD-12): the verify-side tasks that re-assert the deployed pin and the
# contracts' support window. Named once because the negative cases RUN these
# exact production task bodies (a copied assertion is not evidence).
_VERIFY_ASSETS_TASK_NAMES = (
    "Read the deployed assets pin file",
    "Assert the deployed assets pin equals the manifest tag",
    "Find the deployed template schema contracts",
    "Read the deployed icons schema contract",
    "Read the deployed desktop schema contract",
    "Read the deployed skins schema contract",
    "Read every deployed template schema contract",
    "Assert the deployed icons schema_major is in the consumer support window",
    "Assert the deployed desktop schema_major is in the consumer support window",
    "Assert the deployed skins schema_major is in the consumer support window",
    "Assert the deployed templates ship at least one schema contract",
    "Assert every deployed template schema_major is in the consumer support window",
)


def _selected_verify_assets_tasks() -> list[dict[str, object]]:
    """Return the named verify tasks in file order (fail if one is missing)."""
    by_name = {str(task.get("name")): task for task in _load_tasks()}
    missing = [name for name in _VERIFY_ASSETS_TASK_NAMES if name not in by_name]
    assert not missing, f"role is missing the S5 tasks {missing}"
    return [by_name[name] for name in _VERIFY_ASSETS_TASK_NAMES]


def _write_deployed_assets(spine: Path, pin: str, majors: dict[str, int]) -> None:
    """Materialize a deployed `<spine>/assets/<tag>/` tree and its pin file."""
    assets_dir = spine / "assets"
    tag_dir = assets_dir / str(_vars()["verify_assets_pinned_tag"])
    (tag_dir / "icons").mkdir(parents=True)
    (tag_dir / "icons" / "schema.json").write_text(
        json.dumps({"schema_major": majors["icons"]}) + "\n"
    )
    template_dir = tag_dir / "templates" / "zsh"
    template_dir.mkdir(parents=True)
    (template_dir / ".zshrc.vars.schema.json").write_text(
        json.dumps({"schema_major": majors["templates"]}) + "\n"
    )
    (tag_dir / "desktop").mkdir()
    (tag_dir / "desktop" / "desktop.yaml").write_text(
        f"schema_major: {majors['desktop']}\n"
    )
    (tag_dir / "skins").mkdir()
    (tag_dir / "skins" / "schema.json").write_text(
        json.dumps({"schema_major": majors["skins"]}) + "\n"
    )
    (assets_dir / "pinned").write_text(pin + "\n")


_SKIN_CONTRACT_BODIES = {
    "appearance-manifest.schema.json": '{"title": "appearance manifest"}\n',
    "appearance-json.schema.json": json.dumps(
        {
            "properties": {
                "version": {"const": 2},
                "surface": {},
                "state": {},
                "type": {},
                "ink": {},
                "layout": {},
            },
            "required": ["version", "surface", "state", "type", "ink", "layout"],
        }
    )
    + "\n",
    "appearance-artifact.schema.json": '{"title": "appearance artifact"}\n',
    "generation-manifest.schema.json": '{"title": "generation manifest"}\n',
    "skin-token.schema.json": '{"title": "skin token"}\n',
    "skin-manifest.schema.json": '{"title": "skin manifest"}\n',
    "skin-json.schema.json": '{"title": "resolved skin"}\n',
}


def _skin_manifest_body(name: str) -> str:
    """A minimal v2-shape manifest: schemaVersion, name and the v2 token paths."""
    terminal_like = name in {"terminal", "terminal-host"}
    panel_radius = 0 if terminal_like else 12
    font_family = (
        "JetBrainsMono Nerd Font, monospace" if terminal_like else "inherit"
    )
    lines = [
        "schemaVersion = 2",
        f'name = "{name}"',
        "",
        "[groups.surface.window]",
        'bg = "alpha(@surface, 0.94)"',
        'border = "@primary"',
        "border-width = 1.5",
        f"radius = {panel_radius}",
        "padding = 11",
        'shadow = "none"',
        'blur = "none"',
        "opacity = 0.94",
        "",
        "[groups.surface.panel]",
        'bg = "alpha(@surface, 0.94)"',
        'border = "@primary"',
        "border-width = 1.5",
        f"radius = {panel_radius}",
        "padding = 11",
        'shadow = "none"',
        'blur = "none"',
        "",
        "[groups.surface.card]",
        'bg = "alpha(@surface_container_high, 0.18)"',
        'border = "alpha(@on_surface, 0.10)"',
        "border-width = 1",
        "radius = 9",
        "padding = 10",
        "",
        "[groups.surface.cell]",
        'bg = "transparent"',
        'border = "transparent"',
        "border-width = 0",
        "radius = 7",
        "padding = 8",
        'hover-bg = "alpha(@on_surface, 0.08)"',
        "",
        "[groups.surface.control]",
        'bg = "transparent"',
        'border = "alpha(@on_surface, 0.26)"',
        "border-width = 1",
        "radius = 7",
        "padding = 4",
        "font-size = 11",
        "font-weight = 600",
        "",
        "[groups.surface.overlay]",
        'bg = "alpha(@surface, 0.62)"',
        'border = "@primary"',
        "border-width = 1",
        f"radius = {panel_radius}",
        "padding = 8",
        'shadow = "none"',
        'blur = "none"',
        "",
        "[groups.surface.pill]",
        'bg = "alpha(@on_surface, 0.12)"',
        'border = "alpha(@on_surface, 0.14)"',
        "border-width = 1",
        "radius = 20",
        "padding = 2",
        "font-size = 9.5",
        "letter-spacing = 0.05",
        "",
        "[groups.state.hover]",
        'fill = "alpha(@on_surface, 0.08)"',
        'ink = "@on_surface"',
        'ring = "@primary"',
        "",
        "[groups.state.selected]",
        'fill = "@primary_container"',
        'ink = "@on_primary_container"',
        'ring = "@primary"',
        "",
        "[groups.state.focus]",
        'fill = "transparent"',
        'ink = "@on_surface"',
        'ring = "@primary"',
        "",
        "[groups.state.disabled]",
        'fill = "transparent"',
        'ink = "alpha(@on_surface, 0.38)"',
        'ring = "transparent"',
        "",
        "[groups.type]",
        f'font-family = "{font_family}"',
        "font-weight = 400",
        "letter-spacing = 0",
        "size-caption = 10.5",
        "size-meta = 11",
        "size-body = 13",
        "size-title = 12.5",
        "size-display = 16",
        "",
        "[groups.ink]",
        'ink = "@on_surface"',
        'ink-dim = "alpha(@on_surface, 0.62)"',
        'accent = "@primary"',
        'accent-muted = "alpha(@primary, 0.18)"',
        'ink-over = "auto"',
        "",
        "[groups.layout.ags]",
        "panel-width = 312",
        "bt-list-spacing = 4",
        "",
    ]
    if name == "paper":
        # The assets branch is authored as explicit SAME-SHAPE groups: a mode
        # override replaces the whole group, not individual roles.
        lines.extend(
            [
                "[mode.light.surface.window]",
                'bg = "@surface_container_lowest"',
                'border = "alpha(@on_surface, 0.16)"',
                "border-width = 1",
                "radius = 6",
                "padding = 11",
                'shadow = "none"',
                'blur = "none"',
                "opacity = 1.0",
                "",
                "[mode.light.surface.panel]",
                'bg = "@surface_container_lowest"',
                'border = "alpha(@on_surface, 0.22)"',
                "border-width = 1",
                "radius = 6",
                "padding = 11",
                'shadow = "none"',
                'blur = "none"',
                "",
                "[mode.light.surface.card]",
                'bg = "@surface_container_low"',
                'border = "alpha(@on_surface, 0.10)"',
                "border-width = 1",
                "radius = 4",
                "padding = 10",
                "",
                "[mode.light.surface.cell]",
                'bg = "transparent"',
                'border = "transparent"',
                "border-width = 0",
                "radius = 3",
                "padding = 8",
                'hover-bg = "alpha(@on_surface, 0.06)"',
                "",
                "[mode.light.surface.control]",
                'bg = "transparent"',
                'border = "alpha(@on_surface, 0.22)"',
                "border-width = 1",
                "radius = 3",
                "padding = 4",
                "font-size = 11",
                "font-weight = 600",
                "",
                "[mode.light.surface.pill]",
                'bg = "alpha(@on_surface, 0.10)"',
                'border = "alpha(@on_surface, 0.16)"',
                "border-width = 1",
                "radius = 20",
                "padding = 2",
                "font-size = 9.5",
                "letter-spacing = 0.05",
            ]
        )
    return "\n".join(lines)


#: The skin class's fixed NON-APP CSS targets. This tuple stands in for the
#: deployed `skins/schema.json` `frozen.non_app_targets` (the assets corpus is a
#: separate repo); the APP targets are never listed -- they are derived from the
#: composition app-list fixture, exactly as production verify derives them.
_SKIN_NON_APP_TARGETS = ("gtk3", "gtk4", "wlogout")
_SKIN_ARTIFACT_FILES = ("rofi.rasi.j2", "kitty.conf.j2")


def _composition_apps_file() -> Path:
    return composition_root() / "dotfiles" / "provisioning" / "apps.yaml"


def _app_target_files(apps_file: Path | None = None) -> list[str]:
    """One `<configDir>.gtk.css.j2` per app in the app list (the ONE rule)."""
    data = yaml.safe_load((apps_file or _composition_apps_file()).read_text())
    assert isinstance(data, dict) and data.get("apps")
    return [f"{item['configDir']}.gtk.css.j2" for item in data["apps"]]


def _skin_target_files(apps_file: Path | None = None) -> list[str]:
    return sorted(
        _app_target_files(apps_file)
        + [f"{name}.gtk.css.j2" for name in _SKIN_NON_APP_TARGETS]
    )


def _write_deployed_skins(
    spine: Path, *, apps_file: Path | None = None
) -> None:
    """Materialize the deployed <spine>/skins v2 data verify reads.

    The CSS target set is derived (app list + the class's non-app targets) so
    adding an app to the fixture app list derives its template here too.
    """
    skins = spine / "skins"
    manifests = skins / "manifests"
    templates = skins / "templates"
    contracts = skins / "contracts"
    for directory in (manifests, templates, contracts):
        directory.mkdir(parents=True, exist_ok=True)
    for name in ("glass", "flat", "paper", "terminal", "terminal-host"):
        (manifests / f"{name}.toml").write_text(_skin_manifest_body(name))
    for template in (*_skin_target_files(apps_file), *_SKIN_ARTIFACT_FILES):
        (templates / template).write_text(
            ".skin { border-radius: {{SKIN_SURFACE_PANEL_RADIUS}}px; "
            "color: {{SKIN_INK_INK}}; }\n"
        )
    (skins / "schema.json").write_text(
        json.dumps(
            {
                "schema_major": 2,
                "canonical": {
                    "tag": "v0.14.0",
                    "vendored": True,
                    "paths": [
                        "schemas/appearance-manifest.schema.json",
                        "schemas/appearance-json.schema.json",
                        "schemas/appearance-artifact.schema.json",
                        "schemas/generation-manifest.schema.json",
                        "schemas/skin-token.schema.json",
                        "schemas/skin-manifest.schema.json",
                        "schemas/skin-json.schema.json",
                    ],
                    "vendored_paths": [
                        "skins/contracts/appearance-manifest.schema.json",
                        "skins/contracts/appearance-json.schema.json",
                        "skins/contracts/appearance-artifact.schema.json",
                        "skins/contracts/generation-manifest.schema.json",
                        "skins/contracts/skin-token.schema.json",
                        "skins/contracts/skin-manifest.schema.json",
                        "skins/contracts/skin-json.schema.json",
                    ],
                    "delegates": {
                        "manifest": "skins/contracts/appearance-manifest.schema.json",
                        "json": "skins/contracts/appearance-json.schema.json",
                        "artifact": "skins/contracts/appearance-artifact.schema.json",
                    },
                    "resolved_document": {
                        "path": "skins/contracts/appearance-json.schema.json"
                    },
                },
                "frozen": {
                    # The class-owned non-app targets; verify DERIVES the app
                    # targets from apps.yaml, so this list carries only gtk3/
                    # gtk4/wlogout.
                    "non_app_targets": list(_SKIN_NON_APP_TARGETS),
                    "token_groups": {
                        "surface": [],
                        "state": [],
                        "type": [],
                        "ink": [],
                        "layout": [],
                    },
                },
            }
        )
        + "\n"
    )
    pin_lines = ["contracts=v0.14.0\n"]
    for name, body in _SKIN_CONTRACT_BODIES.items():
        (contracts / name).write_text(body)
        pin_lines.append(
            f"sha256 {hashlib.sha256(body.encode()).hexdigest()} {name}\n"
        )
    (contracts / "PIN").write_text("".join(pin_lines))


def _rewrite_skin_schema(install: Path, mutate: Callable[[dict[str, Any]], None]) -> None:
    """Mutate the deployed skins envelope through the production JSON shape."""
    path = install / "skins" / "schema.json"
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data) + "\n")


def _verify_assets_extra_vars(spine: Path) -> dict[str, object]:
    """Resolve the verify asset vars against a fabricated spine (no host state)."""
    data = _vars()
    assets_dir = str(spine / "assets")
    tag = str(data["verify_assets_pinned_tag"])
    return {
        "verify_assets_dir": assets_dir,
        "verify_assets_pinned_file": str(data["verify_assets_pinned_file"]).replace(
            "{{ verify_assets_dir }}", assets_dir
        ),
        "verify_assets_pinned_tag": tag,
        "verify_assets_tag_dir": str(data["verify_assets_tag_dir"])
        .replace("{{ verify_assets_dir }}", assets_dir)
        .replace("{{ verify_assets_pinned_tag }}", tag),
        "verify_assets_schema_support": data["verify_assets_schema_support"],
    }


def _run_verify_assets_tasks(
    tmp_path: Path,
    tasks: list[dict[str, object]],
    extra_vars: dict[str, object],
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run the S5 verify tasks as a minimal hermetic play (localhost, no facts)."""
    ansible_playbook = shutil.which("ansible-playbook")
    if ansible_playbook is None:
        pytest.skip("ansible-playbook not installed; skipping task execution")
    playbook = tmp_path / "play.yml"
    playbook.write_text(
        yaml.safe_dump(
            [
                {
                    "name": "S5 verify assets probe",
                    "hosts": "localhost",
                    "gather_facts": False,
                    "vars": extra_vars,
                    "tasks": tasks,
                }
            ],
            sort_keys=False,
        )
    )
    env = dict(os.environ)
    env["ANSIBLE_CONFIG"] = str(_ANSIBLE_DIR / "ansible.cfg")
    command = [ansible_playbook, "-i", "localhost,", "-c", "local"]
    if check:
        command.append("--check")
    command.append(str(playbook))
    return subprocess.run(command, capture_output=True, text=True, env=env)


# BUG-013: the asset-OUTCOME tasks (inode type + the derived icon-group dirs).
# The group list is read from the deployed corpus, never hand-listed, so the
# v1.5.0 media merge cannot leave a stale second inventory behind.
_VERIFY_ASSET_OUTCOME_TASK_NAMES = (
    "Check assets deployed",
    "Assert assets deployed with correct types",
    "Read the deployed icon corpus group map",
    "Check every icon corpus group's canonical template directory",
    "Assert every icon corpus group has its canonical template directory",
)


def _selected_verify_asset_outcome_tasks() -> list[dict[str, object]]:
    by_name = {str(task.get("name")): task for task in _load_tasks()}
    missing = [
        name for name in _VERIFY_ASSET_OUTCOME_TASK_NAMES if name not in by_name
    ]
    assert not missing, f"role is missing the BUG-013 asset tasks {missing}"
    return [by_name[name] for name in _VERIFY_ASSET_OUTCOME_TASK_NAMES]


def _run_verify_asset_outcome_tasks(
    tmp_path: Path, install: Path
) -> subprocess.CompletedProcess[str]:
    """Run the production asset-outcome tasks against a temp spine."""
    data = _vars()
    return _run_verify_assets_tasks(
        tmp_path,
        _selected_verify_asset_outcome_tasks(),
        {
            "install_dir": str(install),
            "verify_asset_dirs": data["verify_asset_dirs"],
            "verify_asset_files": data["verify_asset_files"],
            "verify_icon_corpus_file": str(install / "icon-mappings" / "icons.yaml"),
            "verify_assets_pinned_tag": data["verify_assets_pinned_tag"],
        },
    )


def _write_asset_outcome_spine(
    install: Path, groups: tuple[str, ...] = ("battery", "capture-tool", "media", "wifi")
) -> None:
    """A minimal v1.5.0-shaped asset spine: non-group dirs + corpus group dirs."""
    (install / "wallpapers").mkdir(parents=True, exist_ok=True)
    (install / "wallpapers" / "default.png").write_bytes(b"\x89PNG")
    (install / "icon-mappings").mkdir(parents=True, exist_ok=True)
    (install / "icon-mappings" / "icons.yaml").write_text(
        yaml.safe_dump(
            {group: {"surface": "wallpaper"} for group in groups}, sort_keys=False
        )
    )
    for group in groups:
        icon = install / "icon-templates" / group / "default" / "default" / "icon.svg"
        icon.parent.mkdir(parents=True, exist_ok=True)
        icon.write_text("<svg/>\n")
    (install / "config" / "theme-producer" / "templates").mkdir(
        parents=True, exist_ok=True
    )
    (install / "config" / "theme-producer" / "templates" / "colors.yaml.j2").write_text(
        "x\n"
    )
    (install / "config" / "weg").mkdir(parents=True, exist_ok=True)
    (install / "config" / "weg" / "effects.yaml").write_text("{}\n")


# The capture-tool AGS GUI moved into the ags-apps unit (slice 5) and deploys
# WHOLE via the live-capture link, so the per-file capture placement/assertion
# parity helpers (`_CAPTURE_SUBTREE` / `_capture_spine_tails`) were retired with
# the per-file coverage locks they served. The unit's sources are asserted by
# `verify_ags_apps_capture_tool_files`; the GUI is no longer placed per file.


def _manifest_entries() -> list[dict[str, str]]:
    data = yaml.safe_load(_MANIFEST_PATH.read_text())
    assert isinstance(data, dict)
    entries = data["entries"]
    assert isinstance(entries, list)
    return [dict(item) for item in entries]


def _fact_gathering_assert_task() -> dict[str, object]:
    """The fail-loud fact-gathering guard: the FIRST task, an assert on
    ansible_facts.env.HOME with a gather_facts fail_msg."""
    tasks = _load_tasks()
    assert tasks, "tasks/main.yml must not be empty"
    first = tasks[0]
    assert _module_key(first) == "ansible.builtin.assert", (
        "the first task must be the fail-loud fact-gathering assert "
        "(role contract — vars derive from ansible_facts.env)"
    )
    return first


def _install_dir_assert_task() -> dict[str, object]:
    """The hardened install_dir seam assert: the SECOND task, with the five
    conditions from settings 2.11."""
    tasks = _load_tasks()
    assert len(tasks) >= 2, "tasks/main.yml must have at least two tasks"
    second = tasks[1]
    assert _module_key(second) == "ansible.builtin.assert", (
        "the second task must be the install_dir seam assert"
    )
    return second


def _system_binary_shell_task() -> dict[str, object]:
    matches = [
        task for task in _shell_tasks() if "verify_system_binaries" in str(task.get("loop", ""))
    ]
    assert len(matches) == 1, (
        f"expected exactly one system-binary shell check; found {len(matches)}"
    )
    return matches[0]


def _cli_tool_shell_task() -> dict[str, object]:
    matches = [task for task in _shell_tasks() if "verify_cli_tools" in str(task.get("loop", ""))]
    assert len(matches) == 1, f"expected exactly one cli-tool shell check; found {len(matches)}"
    return matches[0]


def _shell_assert_task(register: str) -> dict[str, object]:
    matches = [task for task in _assert_tasks() if register in str(_module(task).get("that", ""))]
    assert len(matches) == 1, (
        f"expected exactly one shell-check assert consuming {register}; found {len(matches)}"
    )
    return matches[0]


def _stat_assert_pairs() -> list[tuple[dict[str, object], dict[str, object]]]:
    """Pair each stat loop with the assert consuming its register, in order."""
    registers = [str(task.get("register")) for task in _stat_tasks()]
    assert len(registers) == len(set(registers)), "stat registers must be unique"
    pairs: list[tuple[dict[str, object], dict[str, object]]] = []
    for register in registers:
        assert_tasks = [
            task for task in _assert_tasks() if register in str(_module(task).get("that", ""))
        ]
        assert len(assert_tasks) == 1, (
            f"expected exactly one assert consuming {register}; found {len(assert_tasks)}"
        )
        stat = next(task for task in _stat_tasks() if task.get("register") == register)
        pairs.append((stat, assert_tasks[0]))
    return pairs


def _managed_link_stat_task() -> dict[str, object]:
    """The layer-1 stat: `stat` with `follow: false` over
    {{ verify_managed_link_dirs }}, registering verify_managed_link_checks."""
    matches = [
        task for task in _stat_tasks() if "verify_managed_link_checks" == str(task.get("register"))
    ]
    assert len(matches) == 1, f"expected exactly one managed-link stat; found {len(matches)}"
    return matches[0]


def _managed_link_islnk_assert_task() -> dict[str, object]:
    """The layer-1 assert: consumes verify_managed_link_checks checking
    stat.islnk for every managed dir."""
    matches = [
        task
        for task in _assert_tasks()
        if "verify_managed_link_checks" in str(_module(task).get("that", ""))
        and "stat.islnk" in str(_module(task).get("that", ""))
    ]
    assert len(matches) == 1, (
        f"expected exactly one islnk assert over verify_managed_link_checks; found {len(matches)}"
    )
    return matches[0]


def _managed_link_target_assert_task() -> dict[str, object]:
    """The layer-2 assert: consumes verify_managed_link_checks asserting no
    broken/wrong lnk_target (every link resolves into the spine)."""
    matches = [
        task
        for task in _assert_tasks()
        if "verify_managed_link_checks" in str(_module(task).get("that", ""))
        and "stat.lnk_target" in str(_module(task).get("that", ""))
    ]
    assert len(matches) == 1, (
        f"expected exactly one lnk_target assert over verify_managed_link_checks; "
        f"found {len(matches)}"
    )
    return matches[0]


def _managed_link_resolve_stat_task() -> dict[str, object]:
    """The layer-3 stat: `stat` with `follow: true` over
    {{ verify_managed_link_dirs }}, registering verify_managed_link_resolve_checks."""
    matches = [
        task
        for task in _stat_tasks()
        if "verify_managed_link_resolve_checks" == str(task.get("register"))
    ]
    assert len(matches) == 1, (
        f"expected exactly one managed-link resolve stat; found {len(matches)}"
    )
    return matches[0]


def _managed_link_resolve_assert_task() -> dict[str, object]:
    """The layer-3 assert: consumes verify_managed_link_resolve_checks asserting
    stat.isdir for every managed dir (the link resolves to a real dir)."""
    matches = [
        task
        for task in _assert_tasks()
        if "verify_managed_link_resolve_checks" in str(_module(task).get("that", ""))
        and "stat.isdir" in str(_module(task).get("that", ""))
    ]
    assert len(matches) == 1, (
        f"expected exactly one managed-link resolve assert; found {len(matches)}"
    )
    return matches[0]


def _config_copy_follow_stat_task() -> dict[str, object]:
    """The layer-3 stat: `stat` with `follow: true` over
    {{ verify_config_copies_targets }}, registering verify_config_copy_checks."""
    matches = [
        task for task in _stat_tasks() if "verify_config_copy_checks" == str(task.get("register"))
    ]
    assert len(matches) == 1, f"expected exactly one config-copy follow stat; found {len(matches)}"
    return matches[0]


def _config_copy_follow_assert_task() -> dict[str, object]:
    """The layer-3 assert: consumes verify_config_copy_checks checking
    stat.isdir for every config-copy target."""
    matches = [
        task
        for task in _assert_tasks()
        if "verify_config_copy_checks" in str(_module(task).get("that", ""))
    ]
    assert len(matches) == 1, (
        f"expected exactly one config-copy resolve assert; found {len(matches)}"
    )
    return matches[0]


def _config_content_stat_task() -> dict[str, object]:
    """The layer-4 stat: `stat` with `follow: true` over
    {{ verify_config_copy_content }}, registering
    verify_config_copy_content_checks."""
    matches = [
        task
        for task in _stat_tasks()
        if "verify_config_copy_content_checks" == str(task.get("register"))
    ]
    assert len(matches) == 1, f"expected exactly one config-content stat; found {len(matches)}"
    return matches[0]


def _config_content_assert_task() -> dict[str, object]:
    """The layer-4 assert: consumes verify_config_copy_content_checks checking
    stat.isreg through the symlink."""
    matches = [
        task
        for task in _assert_tasks()
        if "verify_config_copy_content_checks" in str(_module(task).get("that", ""))
    ]
    assert len(matches) == 1, f"expected exactly one config-content assert; found {len(matches)}"
    return matches[0]


def _itr_list_task() -> dict[str, object]:
    matches = [task for task in _command_tasks() if "itr list" in _module_text(task)]
    assert len(matches) == 1, f"expected exactly one itr list gate task; found {len(matches)}"
    return matches[0]


class TestVerifyRoleTree:
    _REQUIRED_FILES = ("tasks/main.yml", "vars/main.yml")

    def test_role_tree_exists(self) -> None:
        for relative in self._REQUIRED_FILES:
            assert (_ROLES_DIR / relative).is_file(), f"missing {relative}"


class TestVerifyTasks:
    def test_tasks_parse_to_list_of_named_tasks(self) -> None:
        tasks = _load_tasks()
        assert tasks, "tasks/main.yml must not be empty"
        for task in tasks:
            assert isinstance(task, dict)
            assert task["name"], "every task must carry a name"

    def test_first_task_is_fail_loud_fact_gathering_assert(self) -> None:
        """Role contract: the FIRST task is the fail-loud fact-gathering guard
        (mirror of config_copies) — resolves the 2.11 deferred flag: an
        aggregator that forgets gather_facts: true dies with a friendly
        message, not an opaque undefined-var traceback."""
        first = _fact_gathering_assert_task()
        module = _module(first)
        that = str(module.get("that", ""))
        assert "ansible_facts.env.HOME is defined" in that, (
            "the guard must assert ansible_facts.env.HOME is defined"
        )
        fail_msg = str(module.get("fail_msg", ""))
        assert "gather_facts" in fail_msg, (
            "the guard's fail_msg must name the gather_facts: true requirement"
        )

    def test_second_task_is_hardened_install_dir_assert(self) -> None:
        """Role contract: the SECOND task is the HARDENED five-condition
        install_dir seam assert from settings 2.11 (this role gates rendered
        files, so it inherits the hardened form that rejects None/relative/
        trailing-slash values before any stat evaluates)."""
        second = _install_dir_assert_task()
        module = _module(second)
        that = str(module.get("that", ""))
        for condition in (
            "install_dir is defined",
            "install_dir is not none",
            "install_dir is string",
            "install_dir | trim | length > 0",
            "regex_search('^/')",
            "regex_search('/$') is none",
        ):
            assert condition in that, f"hardened assert must include {condition!r}"
        assert second.get("when") is None, "the seam assert must be ungated"

    def test_system_binary_and_cli_tool_checks_use_shell_command_v(self) -> None:
        """Criterion 2 + 3: the binary/tool checks are `ansible.builtin.shell`
        running `command -v <item>` (a SHELL BUILTIN — free-form shell task),
        looping the vars, with changed_when: false / failed_when: false so a
        missing binary never fails the check task itself (the assert decides)."""
        for task in (_system_binary_shell_task(), _cli_tool_shell_task()):
            text = _module_text(task)
            assert "command -v" in text, (
                f"{task.get('name')!r} must run `command -v` (shell builtin → shell module)"
            )
            assert task.get("changed_when") is False
            assert task.get("failed_when") is False
            # This assertion used to require `when is None`, with the rationale
            # "shell checks are skipped under --check by ansible-core; the assert
            # is the gated half". That pinned the DEFECT as intended behaviour:
            # it is why these two probes survived every gate sweep, and it is
            # strictly weaker than the invariant they now satisfy — leaning on
            # the library short-circuit means the gate is inherited, not
            # declared, and `shell` is documented check_mode: support: PARTIAL.
            # The short-circuit also FABRICATES rc: 0 for a probe that never
            # ran. Requiring the explicit gate is therefore a strengthening, not
            # a relaxation (harden-verify-probes-and-manifest).
            assert task.get("when") == "not ansible_check_mode", (
                f"{task.get('name')!r} must declare its check gate rather than "
                "inherit ansible-core's short-circuit"
            )

    def test_cli_tool_check_prepends_cli_bin_dir_to_path(self) -> None:
        """Criterion 3: the cli-tool check prepends {{ verify_cli_bin_dir }} to
        PATH so uv-installed tools resolve right after cli_tools installed
        them (mirror of default_palette) — without it the bootstrap chain would
        FALSE-FAIL when ~/.local/bin is not on the inherited PATH."""
        task = _cli_tool_shell_task()
        env = task.get("environment")
        assert isinstance(env, dict), "cli-tool check must set environment"
        assert "PATH" in env
        assert "verify_cli_bin_dir" in str(env["PATH"]), (
            "cli-tool check PATH must prepend verify_cli_bin_dir"
        )

    def test_desktop_entry_set_is_asserted_on_the_deployed_host(self) -> None:
        """AD-10 layer 3, half one: the deployed set is present. The stat loops
        `verify_desktop_entry_files` and the assert consumes it, so a missing
        entry (never deployed, or skipped for a missing optional binary) fails."""
        stat = next(
            task
            for task in _stat_tasks()
            if "verify_desktop_entry_files" in str(task.get("loop", ""))
        )
        assert str(_module(stat).get("path")) == "{{ item }}"
        register = str(stat.get("register"))
        assert register == "verify_desktop_entry_checks"
        assert_tasks = [
            task
            for task in _assert_tasks()
            if register in str(_module(task).get("that", ""))
        ]
        assert len(assert_tasks) == 1, (
            f"expected exactly one assert consuming {register}; found {len(assert_tasks)}"
        )
        assert_task = assert_tasks[0]
        assert assert_task.get("when") == "not ansible_check_mode"
        assert "stat.isreg" in str(_module(assert_task).get("that", ""))

    def test_every_deployed_exec_binary_is_resolved(self) -> None:
        """AD-10 layer 3, half two: each DEPLOYED entry's own Exec line is read
        and its argv[0] resolved (absolute → executable, bare → `command -v`).
        Reading the deployed artifact — not the corpus — is what makes a stale or
        hand-edited host entry fail here."""
        probe = next(
            task
            for task in _command_tasks()
            if "verify_desktop_entry_files" in str(task.get("loop", ""))
        )
        argv = _module(probe).get("argv")
        assert isinstance(argv, list) and argv[:2] == ["sh", "-c"], argv
        script = "\n".join(argv)
        assert "grep -m1 '^Exec='" in script
        assert "command -v" in script
        assert probe.get("changed_when") is False
        assert probe.get("failed_when") is False
        assert probe.get("when") == "not ansible_check_mode", (
            "the probe must declare its check gate (a short-circuited probe "
            "fabricates rc: 0)"
        )
        assert_task = _shell_assert_task("verify_desktop_exec_checks")
        assert "rejectattr('rc', 'equalto', 0)" in str(
            _module(assert_task).get("that")
        )
        assert assert_task.get("when") == "not ansible_check_mode"

    def test_bin_script_assert_requires_executability(self) -> None:
        """AD-10 layer 3: "exists and is executable" — a present but non-0755
        launcher is still a dead key, so the assert checks stat.executable for
        every entry, not just stat.exists."""
        assert_task = _shell_assert_task("verify_bin_script_checks")
        that = str(_module(assert_task).get("that"))
        assert "stat.executable" in that
        assert "stat.exists" in that
        assert assert_task.get("when") == "not ansible_check_mode"

    def test_itr_pin_is_asserted_by_execution(self) -> None:
        """AD-11: `command -v itr` is green for ANY version, so verify must
        assert the PIN: the tag-qualified checkout exists, the pin record
        contains the tag, and `itr --version` reports the pinned contract
        token. Mirrors the ags_apps `lnk_target is search(<tag>)` precedent."""
        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]

        stat_name = "Check the pinned itr checkout and its pin record"
        assert stat_name in names, f"missing task {stat_name!r}"
        stat_task = tasks[names.index(stat_name)]
        assert _module_key(stat_task) == "ansible.builtin.stat"
        loop = str(stat_task.get("loop"))
        assert "verify_itr_checkout" in loop and "verify_itr_pin_file" in loop, (
            "the stat pair must cover the checkout dir and the pin record"
        )
        assert stat_task.get("register") == "verify_itr_checkout_checks"

        slurp_name = "Read the itr pin record"
        assert slurp_name in names, f"missing task {slurp_name!r}"
        slurp_task = tasks[names.index(slurp_name)]
        assert _module_key(slurp_task) == "ansible.builtin.slurp"
        assert _module(slurp_task).get("src") == "{{ verify_itr_pin_file }}"
        assert slurp_task.get("when") == "not ansible_check_mode"

        version_name = "Read the installed itr version handshake"
        assert version_name in names, f"missing task {version_name!r}"
        version_task = tasks[names.index(version_name)]
        assert _module_key(version_task) == "ansible.builtin.command"
        argv = _module(version_task).get("argv")
        assert isinstance(argv, list)
        assert argv[0].endswith("/itr") and argv[1] == "--version"
        assert version_task.get("when") == "not ansible_check_mode"
        assert version_task.get("changed_when") is False
        assert version_task.get("failed_when") is False

        assert_name = "Assert the itr checkout is the pinned tag and reports the pinned contract"
        assert assert_name in names, f"missing task {assert_name!r}"
        assert_task = tasks[names.index(assert_name)]
        assert _module_key(assert_task) == "ansible.builtin.assert"
        that = str(_module(assert_task).get("that"))
        assert "verify_itr_checkout_checks.results[0].stat.isdir" in that
        assert "verify_itr_checkout_checks.results[1].stat.isreg" in that
        assert "verify_itr_checkout is search(verify_itr_version)" in that, (
            "the tag must appear in the checkout PATH (ags_apps lnk_target style)"
        )
        assert "b64decode | trim == verify_itr_version" in that, (
            "the pin record content must EQUAL the tag, not merely mention it"
        )
        assert "verify_itr_version_check.rc == 0" in that
        assert "'contract ' ~ verify_itr_contract_version in verify_itr_version_check.stdout" in that
        assert assert_task.get("when") == "not ansible_check_mode"
        assert names.index(stat_name) < names.index(assert_name)

    def test_shell_check_asserts_are_check_gated(self) -> None:
        """The assert halves of both shell checks must be gated
        `when: not ansible_check_mode` (a dry run must never fail on
        host-state preconditions).

        This gate is what makes gating the PROBE safe (see
        `test_every_probe_task_is_check_gated`): a conditionally-skipped
        register carries no `results` key, so the assert must be skipped in the
        same breath as the probe, or `bootstrap.yaml --check` aborts with
        "object of type 'dict' has no attribute 'results'".
        """
        for register in ("verify_system_binary_checks", "verify_cli_tool_checks"):
            assert_task = _shell_assert_task(register)
            assert assert_task.get("when") == "not ansible_check_mode", (
                f"assert consuming {register} must be gated when: not ansible_check_mode"
            )

    def test_every_state_assert_is_check_gated(self) -> None:
        """Check-mode discipline: every ASSERT on state existence/isdir/rc is
        gated `when: not ansible_check_mode` so bootstrap.yaml --check stays
        clean on a partially-provisioned host (the real dotfiles-provision
        verify is the authoritative gate). The leading CONFIG seam asserts
        (fact, install_dir, list-not-empty, name-safety) are ungated — they
        check variables/configuration, not host state, and must fail under
        --check too."""
        ungated_seam_asserts = {
            "Assert fact-gathering provided HOME",
            "Assert install_dir seam is provided",
            "Assert verify list vars are not empty",
            "Assert binary and tool names are safe identifiers",
            "Assert composition manifests seam is provided",
            "Assert every AGS app is standalone and the surfaces are unique",
            "Assert the program tuple names exactly the three program tags",
        }
        for task in _load_tasks():
            if task.get("name") in ungated_seam_asserts:
                continue
            if _module_key(task) == "ansible.builtin.assert":
                when = task.get("when")
                clauses = when if isinstance(when, list) else [when]
                assert "not ansible_check_mode" in clauses, (
                    f"state assert {task.get('name')!r} must be gated when: not "
                    "ansible_check_mode (bootstrap --check cleanliness); extra "
                    "conditions are allowed in a list, the gate clause is not"
                )

    def test_criterion_6_checks_current_palette_only(self) -> None:
        """Criterion 6 (Generations v3): the palette gate stats ONLY
        {{ verify_state_current_palette_dir }}/<file> through the one
        `current` pointer (the runtime seed is the single producer — no
        generated/ OR-leg). The stat sets
        `follow: true` EXPLICITLY: the installed ansible-core's stat module
        defaults follow to FALSE (verified against the argument spec), so
        only an explicit follow resolves a healthy runtime symlink chain
        (current/colors.conf -> cache/palettes/<ph>/colors.conf) to isreg,
        while a DANGLING runtime symlink correctly fails (filesystem is
        authority, NFR-3)."""
        cur = next(
            (t for t in _stat_tasks() if t.get("register") == "verify_palette_current_checks"),
            None,
        )
        assert cur is not None, (
            "missing the runtime current-dir stat loop (criterion 6, Epic 4)"
        )
        assert "generated/palettes" not in str(_load_tasks()), (
            "criterion 6 must not reference generated/palettes (Epic 4 removed it)"
        )
        assert "{{ verify_palette_files }}" in str(cur.get("loop", ""))
        assert "{{ verify_state_current_palette_dir }}" in str(
            _module(cur).get("path", "")
        ), "the gate must stat {{ verify_state_current_palette_dir }}/<file>"
        assert _module(cur).get("follow") is True, (
            "the current-dir stat must pass follow: true EXPLICITLY (the stat "
            "module defaults follow to False in the installed ansible-core — a "
            "healthy runtime symlink chain must resolve to isreg; a dangling "
            "link must fail)"
        )

        assert_task = next(
            (
                t
                for t in _assert_tasks()
                if "verify_palette_current_checks" in str(_module(t).get("that", ""))
            ),
            None,
        )
        assert assert_task is not None, (
            "expected ONE assert consuming the criterion-6 current register"
        )
        that = str(_module(assert_task).get("that", ""))
        assert "map(attribute='stat.isreg', default=false)" in that, (
            "the assert must map stat.isreg with a default (absent on missing "
            "paths — a bare selectattr would break the pairing)"
        )
        assert assert_task.get("when") == "not ansible_check_mode", (
            "the criterion-6 assert must be check-gated (state assert discipline)"
        )
        fail_msg = str(_module(assert_task).get("fail_msg", ""))
        assert "verify_state_current_dir" in fail_msg, (
            "fail_msg must name the runtime current dir (and the wallpaper-set "
            "remedy, not a deleted playbook)"
        )

    def test_every_probe_task_is_check_gated(self) -> None:
        """The role-wide check-gate invariant: EVERY host-state probe — BOTH
        `ansible.builtin.command` AND `ansible.builtin.shell` — declares
        `when: not ansible_check_mode`.

        Why this must cover `shell` (harden-verify-probes-and-manifest): the
        command-only form of this invariant was green while four probes were
        ungated — the two `pacman -Q` Astal binding probes, and the two
        `command -v` PATH probes. `shell` is documented check_mode: support:
        PARTIAL exactly like `command`, and ansible-core's short-circuit
        FABRICATES rc: 0 for a probe that never ran, so the gate must be
        declared rather than inherited from the library. An invariant scoped
        to `command` cannot see a `shell` defect at all, which is the failure
        mode that let them through.
        """
        probes = _probe_tasks()
        assert probes, "expected the role to have command/shell probes"
        ungated = _ungated_probe_problems(probes)
        assert ungated == [], (
            "every host-state probe must declare when: not ansible_check_mode "
            "(a short-circuited probe fabricates rc: 0, and a conditionally "
            "skipped register carries no rc/results key at all, so an "
            "ungated consumer aborts bootstrap.yaml --check):\n"
            + "\n".join(ungated)
        )

    def test_settings_parse_gate_tasks_exist_and_are_check_gated(self) -> None:
        """AC 3: the settings parse-gate command tasks (weg info / itr list)
        exist, are `ansible.builtin.command`, and are gated
        `when: not ansible_check_mode` (command tasks skip under --check).

        The loop iterates PROBE tasks (command AND shell), not just command:
        the narrowed loop was the reason an ungated `shell` probe was
        invisible. Kept as its own test so the AC-3 parse gate keeps its own
        failure message distinct from the role-wide invariant's."""
        gate_names = {
            "Gate weg settings parse",
            "Gate itr list against icons.yaml",
        }
        names = {str(task.get("name")) for task in _probe_tasks()}
        assert gate_names.issubset(names), (
            f"expected the parse-gate command tasks; found {names}"
        )
        for task in _probe_tasks():
            gate = _ungated_probe_problems([task])
            assert gate == [], (
                f"probe {task.get('name')!r} ({_module_key(task)}) must be "
                "check-gated"
            )
        parse_asserts = [
            task
            for task in _assert_tasks()
            if "verify_weg_gate" in str(_module(task).get("that", ""))
            or "verify_itr_gate" in str(_module(task).get("that", ""))
        ]
        assert len(parse_asserts) == 1, (
            f"expected exactly one parse-gate assert; found {len(parse_asserts)}"
        )
        assert parse_asserts[0].get("when") == "not ansible_check_mode"

    def test_weg_gate_points_effects_at_the_spine_catalog(self) -> None:
        """The WEG parse gate must read the effects catalog the assets role
        emitted at <install>/config/weg/effects.yaml (config-in-spine
        2026-08-16; spec chaining-spine.md: env
        WALLPAPER_EFFECTS_CONFIG_FILE_PATH), NOT the XDG
        ~/.config/weg/effects.yaml fallback the installer never writes."""
        task = next(
            (t for t in _command_tasks() if str(t.get("name")) == "Gate weg settings parse"),
            None,
        )
        assert task is not None, "missing 'Gate weg settings parse' task"
        env = task.get("environment")
        assert isinstance(env, dict), "weg gate must set environment"
        assert env.get("WALLPAPER_EFFECTS_CONFIG_FILE_PATH") == ("{{ verify_weg_effects_path }}"), (
            "weg gate must wire WALLPAPER_EFFECTS_CONFIG_FILE_PATH to the spine catalog"
        )
        assert str(_vars().get("verify_weg_effects_path")) == (
            "{{ install_dir | trim }}/config/weg/effects.yaml"
        ), "verify_weg_effects_path must be the trim-locked spine config/weg/effects.yaml"

    def test_settings_spine_extraction_is_dynamic_and_check_gated(self) -> None:
        """Criterion 5 part 2 (review finding 2026-08-13): the spine-target
        gate READS each rendered settings.toml and stats the paths it actually
        references (parse ≠ works) — it must not be a static list. The
        extraction task is an `ansible.builtin.command` (argv form — no shell
        splitting), check-gated, and consumes verify_settings_files +
        verify_settings_spine_keys."""
        extraction = next(
            (
                task
                for task in _command_tasks()
                if "Extract spine paths referenced by rendered settings" == str(task.get("name"))
            ),
            None,
        )
        assert extraction is not None, (
            "expected an extraction command task reading the rendered settings"
        )
        assert extraction.get("when") == "not ansible_check_mode", (
            "the extraction command must be check-gated (command tasks skip under --check)"
        )
        argv = str(_module(extraction).get("argv", ""))
        assert "verify_settings_files" in str(extraction.get("loop", ""))
        assert "verify_settings_spine_keys" in argv
        assert "tomllib" in argv, (
            "the extraction must parse TOML (tomllib) to read the rendered paths"
        )
        assert "ansible_python_interpreter" in argv, (
            "the extraction must run with the ansible python (tomllib is "
            "stdlib >= 3.12, the project floor)"
        )
        stat = next(
            (
                task
                for task in _stat_tasks()
                if "verify_settings_referenced_targets" in str(task.get("loop", ""))
            ),
            None,
        )
        assert stat is not None, "expected a stat loop over the extracted referenced targets"
        assert stat.get("when") == "not ansible_check_mode"
        assert_task = next(
            (
                task
                for task in _assert_tasks()
                if "verify_settings_target_checks" in str(_module(task).get("that", ""))
            ),
            None,
        )
        assert assert_task is not None, "expected an assert consuming verify_settings_target_checks"
        that = str(_module(assert_task).get("that", ""))
        assert "verify_settings_extracted.results | selectattr('rc', 'equalto', 0)" in that, (
            "the assert must fail loudly when an extraction command failed "
            "(missing/unparseable settings file, renamed key)"
        )
        assert "verify_settings_referenced_targets | length > 0" in that, (
            "the assert must be non-vacuous (empty extraction must fail)"
        )
        assert assert_task.get("when") == "not ansible_check_mode"

    def test_itr_list_task_pins_icons_yaml_not_defaults(self) -> None:
        """AC 3 / SPEC.md#51: the ITR gate is `itr list <install>/
        icon-mappings/icons.yaml --config <itr settings dest>` — NOT
        defaults.yaml (which lacks a `variants` field and is not listable)."""
        task = _itr_list_task()
        text = _module_text(task)
        assert "verify_itr_list_target" in text, (
            "itr gate must consume the verify_itr_list_target var (trim lock)"
        )
        assert "--config" in text
        assert "{{ verify_xdg_config_home }}/itr/settings.toml" in text, (
            "itr gate --config must reference the ITR settings dest"
        )
        env = task.get("environment")
        assert isinstance(env, dict) and "verify_cli_bin_dir" in str(env.get("PATH", "")), (
            "itr gate must prepend verify_cli_bin_dir to PATH"
        )
        target = str(_vars()["verify_itr_list_target"])
        assert "icon-mappings/icons.yaml" in target, (
            "verify_itr_list_target must pin icon-mappings/icons.yaml (SPEC.md#51)"
        )
        assert "defaults.yaml" not in target, (
            "verify_itr_list_target must NOT reference defaults.yaml (SPEC.md#51)"
        )

    def test_shell_tools_clone_check_exists_and_is_check_gated(self) -> None:
        """Criterion 11 (zsh_tools): verify asserts the shell-tool clones
        (~/.oh-my-zsh, ~/.pyenv, ~/.nvm) exist as dirs. The stat task must loop
        over the shell.* dirs (the same source of truth zsh_tools uses) and the
        assert must be check-gated like every other state assert."""
        stat_task = None
        for task in _stat_tasks():
            if "verify_shell_tool_dirs" in str(task.get("register", "")):
                stat_task = task
                break
        assert stat_task is not None, "expected a verify_shell_tool_dirs stat task"
        loop = stat_task.get("loop", [])
        text = str(loop)
        assert "shell.oh_my_zsh_dir" in text
        assert "shell.pyenv_dir" in text
        assert "shell.nvm_dir" in text

        assert_tasks = [
            task
            for task in _assert_tasks()
            if "verify_shell_tool_dirs" in str(_module(task).get("that", ""))
        ]
        assert len(assert_tasks) == 1, (
            f"expected exactly one shell-tools assert; found {len(assert_tasks)}"
        )
        that = str(_module(assert_tasks[0]).get("that", ""))
        assert ".stat.exists" in that and ".stat.isdir" in that, (
            "shell-tools assert must check exists AND isdir"
        )
        assert assert_tasks[0].get("when") == "not ansible_check_mode"

    def test_managed_config_dirs_are_symlinks_into_the_spine(self) -> None:
        """Criterion 9 (config-in-spine 2026-08-16): the managed config dirs
        are SYMLINKS into the spine (~/.config/<name> -> <install>/config/<name>),
        so the real-dir check is REPLACED by the 5-layer symlink check
        (docs/02-config-in-spine-pattern.md):
          layer 1 — a `stat` with `follow: false` over verify_managed_link_dirs
                    asserts `stat.islnk` for every managed dir (it IS a link);
          layer 2 — an assert on `stat.lnk_target` proves no link is broken and
                    every target resolves in the spine (exact-target is locked by
                    config_links; here the no-broken-link assert guards the
                    unprovisioned case);
          layer 3 — a `stat` with `follow: true` over verify_config_copies_targets
                    asserts `stat.isdir` (the link resolves to a real dir);
          layer 4 — a `stat` over verify_config_copy_content asserts
                    `stat.isreg` THROUGH the link (content reachable);
          layer 5 — the parse gates (weg/itr info --config) read the
                    settings THROUGH the link — covered by
                    test_settings_parse_gate_tasks_exist_and_are_check_gated.
        All tasks gated `when: not ansible_check_mode`."""
        stat = _managed_link_stat_task()
        assert _module(stat).get("follow") is False, (
            "layer-1 stat must pass follow: false (a real dir reports "
            "islnk: false — only symlinks pass the islnk count)"
        )
        assert "{{ verify_managed_link_dirs }}" in str(stat.get("loop", ""))
        assert stat.get("when") == "not ansible_check_mode"

        islnk_assert = _managed_link_islnk_assert_task()
        that = str(_module(islnk_assert).get("that", ""))
        assert "stat.islnk" in that
        assert "verify_managed_link_dirs | length" in that
        assert islnk_assert.get("when") == "not ansible_check_mode"

        target_assert = _managed_link_target_assert_task()
        that = str(_module(target_assert).get("that", ""))
        assert "stat.lnk_target" in that
        assert target_assert.get("when") == "not ansible_check_mode"

        resolve_stat = _managed_link_resolve_stat_task()
        assert _module(resolve_stat).get("follow") is True, (
            "layer-3 stat must pass follow: true (resolve the link target)"
        )
        assert "{{ verify_managed_link_dirs }}" in str(resolve_stat.get("loop", ""))
        assert resolve_stat.get("when") == "not ansible_check_mode"

        resolve_assert = _managed_link_resolve_assert_task()
        that = str(_module(resolve_assert).get("that", ""))
        assert "stat.isdir" in that
        assert "verify_managed_link_dirs | length" in that
        assert resolve_assert.get("when") == "not ansible_check_mode"

        follow_stat = _config_copy_follow_stat_task()
        assert _module(follow_stat).get("follow") is True, (
            "layer-3 stat must pass follow: true (resolve through the link)"
        )
        assert "{{ verify_config_copies_targets }}" in str(follow_stat.get("loop", ""))
        assert follow_stat.get("when") == "not ansible_check_mode"

        follow_assert = _config_copy_follow_assert_task()
        that = str(_module(follow_assert).get("that", ""))
        assert "stat.isdir" in that
        assert "verify_config_copies_targets | length" in that
        assert follow_assert.get("when") == "not ansible_check_mode"

        content_stat = _config_content_stat_task()
        assert _module(content_stat).get("follow") is True, (
            "layer-4 stat must pass follow: true (content read through the link)"
        )
        assert "{{ verify_config_copy_content }}" in str(content_stat.get("loop", ""))
        assert content_stat.get("when") == "not ansible_check_mode"

        content_assert = _config_content_assert_task()
        that = str(_module(content_assert).get("that", ""))
        assert "stat.isreg" in that
        assert "verify_config_copy_content | length" in that
        assert content_assert.get("when") == "not ansible_check_mode"

    def _btop_theme_stat_task(self) -> dict[str, object]:
        matches = [
            task
            for task in _stat_tasks()
            if "verify_btop_theme_checks" == str(task.get("register"))
        ]
        assert len(matches) == 1, (
            f"expected exactly one btop themes-dir + theme-files stat; found {len(matches)}"
        )
        return matches[0]

    def test_btop_integration_is_verified(self) -> None:
        """provision-btop-config: verify gates the rendered btop.conf, the
        spine's themes/ dir, and all three generated themes. The themes are
        statted with follow: true so a DANGLING consumer pointer fails — which
        is precisely the state in which btop silently falls back to
        Default_theme with no error."""
        conf_stat = [
            task for task in _stat_tasks() if "verify_btop_conf_stat" == str(task.get("register"))
        ]
        assert len(conf_stat) == 1
        assert _module(conf_stat[0]).get("follow") is True
        assert "{{ verify_btop_config_path }}" in str(_module(conf_stat[0]).get("path"))

        theme_stat = self._btop_theme_stat_task()
        assert _module(theme_stat).get("follow") is True
        loop = str(theme_stat.get("loop", ""))
        assert "verify_btop_themes_dir" in loop and "verify_btop_theme_paths" in loop
        theme_asserts = [
            task
            for task in _assert_tasks()
            if "verify_btop_theme_checks" in str(_module(task).get("that", ""))
        ]
        assert theme_asserts[0].get("when") == "not ansible_check_mode", (
            "the theme-files assert must be check-gated (bootstrap --check must "
            "stay clean on a partially-provisioned host)"
        )

        grep_tasks = [
            task
            for task in _load_tasks()
            if _module_key(task) == "ansible.builtin.command"
            and "verify_btop_conf_grep" in str(task.get("register", ""))
        ]
        assert len(grep_tasks) == 1
        assert grep_tasks[0].get("failed_when") is False, (
            "the btop.conf grep must not hard-fail the play — the ASSERTS below "
            "own the failure message (same pattern as the kitty/wlogout gates)"
        )

        themed = [
            task
            for task in _assert_tasks()
            if "verify_btop_selected_stat" in str(_module(task).get("that", ""))
        ]
        assert len(themed) == 1, "exactly one assert must gate the selected theme"
        assert "btop_theme.cpp" in str(_module(themed[0]).get("fail_msg", "")), (
            "the selected-theme failure must carry the btop source citation "
            "(a wrong name makes btop fall back to Default_theme silently)"
        )

        saved = [
            task
            for task in _assert_tasks()
            if "verify_btop_save_config_on_exit" in str(_module(task).get("that", ""))
        ]
        assert len(saved) == 1, "exactly one assert must pin save_config_on_exit"
        assert "btop_config.cpp" in str(_module(saved[0]).get("fail_msg", "")), (
            "the save_config_on_exit failure must carry the btop source citation "
            "— it is the one non-cosmetic setting in the whole integration"
        )

        asserts = [
            task
            for task in _assert_tasks()
            if "verify_btop_theme_checks" in str(_module(task).get("that", ""))
        ]
        assert len(asserts) == 1
        that = str(_module(asserts[0]).get("that"))
        assert "stat.isdir" in that, "the themes/ DIR itself must be gated"
        assert "selectattr('isreg')" in that, (
            "all three theme files must be gated as regular files after "
            "following the pointer chain"
        )
        assert "verify_btop_theme_files | length" in that, (
            "the count assert must be anchored to the LIST LENGTH — a list "
            "shrunk to 0 would otherwise make the gate vacuously green"
        )

    def test_btop_vars_pin_the_default_and_the_critical_setting(self) -> None:
        data = _vars()
        assert data["verify_btop_default_theme"] == "colors.btop.theme", (
            "the fallback theme must be the generated FILE NAME btop matches on "
            "— the active theme itself is a repo-owned setting resolved from "
            "btop.conf at verify time (btop-theme-deployment)"
        )
        assert str(data["verify_btop_save_config_on_exit"]) == "false"
        assert [str(f) for f in data["verify_btop_theme_files"]] == [
            "colors.btop.theme",
        ]
        assert str(data["verify_btop_spine_dir"]) == "{{ install_dir | trim }}/config/btop"
        assert str(data["verify_btop_config_path"]) == "{{ verify_btop_spine_dir }}/btop.conf"
        assert str(data["verify_btop_themes_dir"]) == "{{ verify_btop_spine_dir }}/themes"

    def test_btop_is_in_the_managed_dir_lists(self) -> None:
        """btop joins BOTH managed-dir lists — they are compared EXACTLY by
        test_managed_link_dirs_parity_with_config_links, so both must change
        together."""
        assert "btop" in list(_vars()["verify_managed_link_dirs"])
        assert "btop" in list(_sibling_vars("config_links")["config_links_managed_dirs"])

    def test_wlogout_legacy_template_absence_is_verified(self) -> None:
        """S3: the stylesheet SOURCE lives only in the pinned corpus, so the
        pre-S3 copy in the spine must fail verify. The stat + assert pair (rather
        than a bare assert) is what names the residue and the role task that
        prunes it — the same shape as the btop/kitty gates above."""
        stat_tasks = [
            task
            for task in _stat_tasks()
            if "verify_wlogout_legacy_template_check" == str(task.get("register"))
        ]
        assert len(stat_tasks) == 1, "exactly one stat must probe the pre-S3 residue"
        stat = stat_tasks[0]
        assert _module(stat).get("follow") is False, (
            "the probe must not follow a link: the residue is a regular file, and "
            "following would let a hand-linked corpus copy pass as absent"
        )
        assert str(_module(stat).get("path")) == "{{ verify_wlogout_legacy_template_path }}"
        assert stat.get("when") == "not ansible_check_mode", (
            "a --check run against a pre-S3 host must stay clean"
        )

        asserts = [
            task
            for task in _assert_tasks()
            if "verify_wlogout_legacy_template_check" in str(_module(task).get("that", ""))
        ]
        assert len(asserts) == 1, "exactly one assert must gate the residue"
        body = _module(asserts[0])
        assert "not verify_wlogout_legacy_template_check.stat.exists" in str(body.get("that"))
        assert "wlogout_config role prunes it" in str(body.get("fail_msg")), (
            "the failure must name the prune that owns the removal, or the operator "
            "has no reproducible fix"
        )
        assert asserts[0].get("when") == "not ansible_check_mode"

    def test_zsh_legacy_template_absence_is_verified(self) -> None:
        """S3: the .zshrc SOURCE lives only in the pinned corpus, so the pre-S3
        `.zshrc.j2` copy in the spine must fail verify. Mirror of the wlogout
        residue gate: a stat + assert pair that names the file and the prune."""
        stat_tasks = [
            task
            for task in _stat_tasks()
            if "verify_zsh_legacy_template_check" == str(task.get("register"))
        ]
        assert len(stat_tasks) == 1, "exactly one stat must probe the pre-S3 zsh residue"
        stat = stat_tasks[0]
        assert _module(stat).get("follow") is False, (
            "the probe must not follow a link: the residue is a regular file, and "
            "following would let a hand-linked corpus copy pass as absent"
        )
        assert str(_module(stat).get("path")) == "{{ verify_zsh_legacy_template_path }}"
        assert stat.get("when") == "not ansible_check_mode", (
            "a --check run against a pre-S3 host must stay clean"
        )

        asserts = [
            task
            for task in _assert_tasks()
            if "verify_zsh_legacy_template_check" in str(_module(task).get("that", ""))
        ]
        assert len(asserts) == 1, "exactly one assert must gate the zsh residue"
        body = _module(asserts[0])
        assert "not verify_zsh_legacy_template_check.stat.exists" in str(body.get("that"))
        assert "zsh_config role prunes it" in str(body.get("fail_msg")), (
            "the failure must name the prune that owns the removal, or the operator "
            "has no reproducible fix"
        )
        assert asserts[0].get("when") == "not ansible_check_mode"

    def test_managed_link_dirs_parity_with_config_links(self) -> None:
        """Parity lock: verify_managed_link_dirs mirrors the config_links
        role's managed dir set EXACTLY — the symlink check must cover every
        dir the config-links role creates (a new managed dir not in verify
        would silently skip its symlink assertion)."""
        data = _vars()
        verify_links = list(data["verify_managed_link_dirs"])
        config_links = list(_sibling_vars("config_links")["config_links_managed_dirs"])
        assert verify_links == config_links, (
            "verify_managed_link_dirs must be parity-EXACT with "
            "config_links_managed_dirs (every managed link is asserted)"
        )

    def _gtk_skeleton_stat_task(self) -> dict[str, object]:
        matches = [
            task
            for task in _stat_tasks()
            if "verify_gtk_skeleton_checks" == str(task.get("register"))
        ]
        assert len(matches) == 1, (
            f"expected exactly one gtk-skeleton stat task; found {len(matches)}"
        )
        return matches[0]

    def _gtk_skeleton_stat_assert_task(self) -> dict[str, object]:
        matches = [
            task
            for task in _assert_tasks()
            if "verify_gtk_skeleton_checks" in str(_module(task).get("that", ""))
        ]
        assert len(matches) == 1, f"expected exactly one gtk-skeleton assert; found {len(matches)}"
        return matches[0]

    def _gtk_grep_gate_task(self) -> dict[str, object]:
        matches = [
            task
            for task in _command_tasks()
            if "verify_gtk_import_checks" == str(task.get("register"))
        ]
        assert len(matches) == 1, f"expected exactly one gtk-import grep gate; found {len(matches)}"
        return matches[0]

    def _gtk_grep_assert_task(self) -> dict[str, object]:
        matches = [
            task
            for task in _assert_tasks()
            if "verify_gtk_import_checks" in str(_module(task).get("that", ""))
        ]
        assert len(matches) == 1, (
            f"expected exactly one gtk-import grep assert; found {len(matches)}"
        )
        return matches[0]

    def test_gtk_skeleton_files_stat_pair_exists_and_is_check_gated(self) -> None:
        """gt-3-1 (criterion 9 layer 4 for the gtk dirs): a stat+assert pair
        over verify_gtk_skeleton_files reads THROUGH the ~/.config/gtk-{3,4}.0
        symlinks (follow: true) and asserts stat.isreg count parity — mirror
        of the verify_config_copy_content pair. Both check-gated."""
        stat_task = self._gtk_skeleton_stat_task()
        assert "{{ verify_gtk_skeleton_files }}" in str(stat_task.get("loop", ""))
        assert _module(stat_task).get("follow") is True, (
            "the skeleton stat must pass follow: true (content read through the link)"
        )
        assert stat_task.get("when") == "not ansible_check_mode"

        assert_task = self._gtk_skeleton_stat_assert_task()
        that = str(_module(assert_task).get("that", ""))
        assert "stat.isreg" in that
        assert "verify_gtk_skeleton_files | length" in that, (
            "the assert must derive its count from verify_gtk_skeleton_files | length"
        )
        assert assert_task.get("when") == "not ansible_check_mode"

    def test_gtk_palette_import_grep_gate_is_a_real_gate(self) -> None:
        """gt-3-1: the grep gate over both skeleton gtk.css files (through the
        ~/.config links, mirroring the wlogout style.css gate) asserts the
        exact `@import "colors.css";` line. The command task registers rc
        (changed_when: false, failed_when: false) and is check-gated; the
        assert consumes the register with rc==0 count parity and is
        check-gated."""
        gate = self._gtk_grep_gate_task()
        text = _module_text(gate)
        assert "grep" in text and "colors" in text, (
            "the gate must grep the skeleton files for the palette import"
        )
        assert "{{ verify_gtk_skeleton_files }}" in str(gate.get("loop", ""))
        assert gate.get("changed_when") is False
        assert gate.get("failed_when") is False
        assert gate.get("when") == "not ansible_check_mode"

        assert_task = self._gtk_grep_assert_task()
        that = str(_module(assert_task).get("that", ""))
        assert "verify_gtk_import_checks.results | selectattr('rc', 'equalto', 0)" in that, (
            "the assert must require rc == 0 for every grepped skeleton file"
        )
        assert "verify_gtk_skeleton_files | length" in that
        assert assert_task.get("when") == "not ansible_check_mode"

    def test_gtk_appearance_import_gate_requires_last_after_palette(self) -> None:
        """F-4.2: verify proves the generated sheet is the LAST import and
        follows exactly one palette import, through the ~/.config links."""
        matches = [
            task
            for task in _command_tasks()
            if "verify_gtk_appearance_import_checks" == str(task.get("register"))
        ]
        assert len(matches) == 1
        gate = matches[0]
        text = _module_text(gate)
        assert "appearance.css" in text and "colors.css" in text
        assert "appearance[0] != len(imports) - 1" in text
        assert "colors[0] > appearance[0]" in text
        assert "{{ verify_gtk_skeleton_files }}" in str(gate.get("loop", ""))
        assert gate.get("changed_when") is False
        assert gate.get("failed_when") is False
        assert gate.get("when") == "not ansible_check_mode"
        asserts = [
            task
            for task in _assert_tasks()
            if "verify_gtk_appearance_import_checks" in str(_module(task).get("that", ""))
        ]
        assert len(asserts) == 1
        assert "verify_gtk_skeleton_files | length" in str(
            _module(asserts[0]).get("that", "")
        )

    def test_rofi_appearance_import_gate_requires_rasi_last_after_palette(self) -> None:
        """F-4.2: the rofi launcher imports the palette once, then the .rasi
        artifact last; a CSS import is never accepted."""
        matches = [
            task
            for task in _command_tasks()
            if "verify_rofi_appearance_import" == str(task.get("register"))
        ]
        assert len(matches) == 1
        gate = matches[0]
        text = _module_text(gate)
        assert "appearance.rasi" in text and "colors.rasi" in text
        assert "appearance[0] != len(imports) - 1" in text
        assert 'value.endswith(".css")' in text
        assert str(gate.get("when")) == "not ansible_check_mode"
        asserts = [
            task
            for task in _assert_tasks()
            if "verify_rofi_appearance_import.rc" in str(_module(task).get("that", ""))
        ]
        assert len(asserts) == 1
        assert "appearance.rasi" in str(_module(asserts[0]).get("fail_msg", ""))

    def test_gtk_skeleton_files_var_pins_both_dirs_through_xdg(self) -> None:
        """The skeleton list pins exactly ~/.config/gtk-{3,4}.0/gtk.css
        (read through the links). settings.ini is deliberately absent
        (user-machine state) and the runtime colors.css pointers are
        deliberately absent (runtime-owned, gt-2-2)."""
        data = _vars()
        files = [str(f) for f in data["verify_gtk_skeleton_files"]]
        assert files == [
            "{{ verify_xdg_config_home }}/gtk-3.0/gtk.css",
            "{{ verify_xdg_config_home }}/gtk-4.0/gtk.css",
        ]
        assert "settings.ini" not in str(data["verify_gtk_skeleton_files"]), (
            "settings.ini must NOT be gated (user-machine state)"
        )

    def test_empty_list_guard_covers_the_gtk_skeleton_files(self) -> None:
        """The vacuous-pass guard covers verify_gtk_skeleton_files — an
        emptied list would make the skeleton + grep asserts pass 0 == 0."""
        matches = [
            task
            for task in _assert_tasks()
            if "verify_system_binaries | length > 0" in str(_module(task).get("that", ""))
        ]
        assert len(matches) == 1, (
            f"expected exactly one empty-list guard assert; found {len(matches)}"
        )
        that = str(_module(matches[0]).get("that", ""))
        assert "verify_gtk_skeleton_files | length > 0" in that, (
            "the empty-list guard must cover verify_gtk_skeleton_files"
        )

    def test_every_guarded_list_var_is_declared_non_empty(self) -> None:
        """Every var named in the non-empty guard must itself be non-empty in
        vars/main.yml.

        The guard asserts `<list> | length > 0` for a hand-maintained set of
        vars, so an emptied list is a two-sided defect: the guard FAILS at
        provision time (an empty list is not > 0) and every count assert over
        that list passes vacuously (0 == 0). The per-var tests above only cover
        the vars someone remembered; this scans the guard's OWN membership, so
        the next list a retirement empties (as `verify_consumer_symlinks` was
        when the bar moved to a unit) fails here instead of at provision time.
        """
        import re

        _clause = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*\|\s*length\s*>\s*0\s*$")
        matches = [
            task
            for task in _assert_tasks()
            if "verify_system_binaries | length > 0" in str(_module(task).get("that", ""))
        ]
        assert len(matches) == 1, (
            f"expected exactly one empty-list guard assert; found {len(matches)}"
        )
        that = _module(matches[0]).get("that")
        assert isinstance(that, list), "the guard's `that` must be a list"
        guarded: list[str] = []
        unparsed: list[str] = []
        for entry in that:
            match = _clause.match(str(entry))
            if match is None:
                unparsed.append(str(entry))
            else:
                guarded.append(match.group(1))
        assert not unparsed, (
            "every guard entry must be a `<var> | length > 0` clause; could not "
            f"parse: {unparsed}"
        )
        data = _vars()
        empty = [name for name in guarded if not data.get(name)]
        assert not empty, (
            f"guarded list var(s) empty or undefined in vars/main.yml: {empty} — "
            "the guard asserts non-empty, so a provision would abort and the "
            "count asserts would pass vacuously; declare real entries or drop "
            "the var from the guard"
        )

    def test_probe_gate_invariant_bites_on_an_ungated_shell_task(self) -> None:
        """NEGATIVE lock: the widened probe-gate invariant must actually FIRE
        on a `shell` task.

        This is the whole point of widening the invariant from `command` to
        `_PROBE_MODULES`. The four real defects it now catches were all
        `ansible.builtin.shell` probes; against the old command-only loop they
        were invisible. So a `command`-only negative test would prove nothing.
        """
        ungated_shell = {
            "name": "Check AstalWp binding package is installed",
            "ansible.builtin.shell": "pacman -Q {{ item }}",
            "loop": "{{ verify_astal_wp_binding_packages }}",
            "register": "verify_astal_wp_binding_checks",
            "changed_when": False,
            "failed_when": False,
        }
        problems = _ungated_probe_problems([ungated_shell])
        assert problems == [
            "ansible.builtin.shell 'Check AstalWp binding package is installed'"
        ], (
            "the widened invariant must flag an ungated shell probe; got "
            f"{problems}. The historical command-only form of this invariant "
            "returned [] for exactly this task — that blind spot is the defect."
        )

    @pytest.mark.parametrize(
        "gate",
        [
            None,
            "ansible_check_mode",
            "not ansible_check_mode and something",
            "verify_probe.rc != 0",
        ],
    )
    def test_probe_gate_invariant_rejects_wrong_gate_values(self, gate: str | None) -> None:
        """The invariant demands the EXACT gate `not ansible_check_mode`.

        A near-miss is not a pass: no gate at all inherits the library
        short-circuit (fabricated rc: 0), a reversed gate runs the probe during
        a dry run, a compound expression makes the gate depend on probe state
        the dry run has no way to know, and a bare `verify_probe.rc != 0`
        dereferences a register that has no `rc` under --check.
        """
        task: dict[str, object] = {
            "name": "Check something",
            "ansible.builtin.command": "true",
            "register": "verify_probe",
            "changed_when": False,
            "failed_when": False,
        }
        if gate is not None:
            task["when"] = gate
        assert _ungated_probe_problems([task]) == [
            "ansible.builtin.command 'Check something'"
        ]

    def test_probe_gate_invariant_accepts_the_correct_gate(self) -> None:
        """The helper must not be a tautology: a correctly gated probe of BOTH
        modules is clean."""
        gated = [
            {
                "name": f"probe {index}",
                "ansible.builtin.shell" if index % 2 else "ansible.builtin.command": "true",
                "when": "not ansible_check_mode",
            }
            for index in range(4)
        ]
        assert _ungated_probe_problems(gated) == []

    def test_probe_gate_invariant_ignores_non_probe_modules(self) -> None:
        """The invariant is scoped to host-state probes. `stat` runs honestly
        under --check with no mutation (the role header says so explicitly),
        and the CONFIG seam asserts must fail under --check too — so a `stat`
        or ungated `assert` is NOT this invariant's business and must not be
        reported as a violation."""
        tasks: list[dict[str, object]] = [
            {"name": "stat a file", "ansible.builtin.stat": {"path": "/tmp/x"}},
            {"name": "Assert install_dir is sane", "ansible.builtin.assert": {"that": ["x"]}},
            {"name": "copy a file", "ansible.builtin.copy": {"src": "a", "dest": "b"}},
        ]
        assert _ungated_probe_problems(tasks) == []

    def test_probe_gate_invariant_covers_the_real_role_both_modules(self) -> None:
        """Sanity on the real file: the role's probe population actually
        includes `shell` tasks, so the widened invariant has teeth on real
        data rather than only on synthetic input."""
        modules = {_module_key(task) for task in _probe_tasks()}
        assert modules == set(_PROBE_MODULES), (
            f"expected both probe modules among the role's probes; found {modules}"
        )

    def test_no_become_anywhere_in_role(self) -> None:
        """User-scoped privilege context: NO become/become_user anywhere —
        everything the role checks lives under the user's config home and
        install_dir."""
        for task in _load_tasks():
            assert "become" not in task, (
                f"task {task.get('name')!r} must not use become (user-scoped role)"
            )
            assert "become_user" not in task

    def test_no_absolute_paths_hardcoded(self) -> None:
        """Trim lock: every path-bearing reference derives from the role vars
        (`{{ verify_xdg_config_home }}`, `{{ install_dir | trim }}`,
        `ansible_facts.env`) — no literal absolute path is baked into any
        task's module body. Hardened scan catches quoted/glued literals."""
        seam_vars = (
            "verify_xdg_config_home",
            "verify_xdg_state_home",
            "verify_state_current_dir",
            "verify_state_appearance_dir",
            "verify_xdg_cache_home",
            "verify_xdg_dirs",
            "verify_install_spine_dirs",
            "verify_install_spine_files",
            "verify_skins_dir",
            "verify_skins_manifests_dir",
            "verify_skins_templates_dir",
            "verify_skins_contracts_dir",
            "verify_skins_schema_file",
            "verify_skins_manifest_paths",
            "verify_skins_template_paths",
            "verify_skins_contract_paths",
            "verify_skins_consumer_pointer_names",
            "verify_assets_dir",
            "verify_assets_tag_dir",
            "verify_assets_pinned_file",
            "verify_settings_files",
            "verify_settings_spine_keys",
            "verify_itr_list_target",
            "verify_config_copy_content",
            "verify_managed_link_dirs",
            "verify_cli_bin_dir",
            "verify_bin_scripts",
            "verify_xdg_data_home",
            "verify_desktop_entry_files",
            "verify_assets_desktop_paths",
            # BUG-004 fixed system paths: SDDM owns /etc/sddm.conf.d and
            # /usr/share/sddm/themes (not the user scope / install spine).
            "verify_sddm_conf",
            "verify_sddm_display_server",
            "verify_sddm_compositor_command",
            "verify_greeter_compositor_packages",
            "verify_pixie_themedir",
            "verify_pixie_main_qml",
            "verify_pixie_repo_ref",
            # Fixed system path: gnome-keyring owns the D-Bus activation file
            # for org.freedesktop.secrets (REQ-046).
            "verify_secret_service_dbus_file",
            "<install>",
            "install_dir",
            "manifests_dir",
            "role_path",
            "verify_ags_platform_unit_dir",
            "verify_icon_consumers_dir",
            "verify_icon_consumers_apps_file",
            "verify_icon_consumers_list_file",
            "verify_icon_corpus_file",
            "verify_icon_rules_script",
            "ansible_facts.env",
        )
        for task in _load_tasks():
            hit = _hardcoded_absolute_path(str(task), seam_vars)
            assert hit is None, (
                f"task {task.get('name')!r} hardcodes an absolute path: {hit!r} (trim lock)"
            )


class TestVerifyConsumerLinks:
    """Generations v3: verify asserts the provisioning-owned stable links."""

    def test_consumer_symlinks_include_palette_and_wlogout_appearance(self) -> None:
        links = _vars()["verify_consumer_symlinks"]
        paths = [str(link["path"]) for link in links]
        targets = {
            str(link["path"]): (str(link["base"]), str(link["target"]))
            for link in links
        }
        for expected, base, target in (
            ("config/gtk-3.0/colors.css", "palette", "colors.gtk.css"),
            ("config/gtk-4.0/colors.css", "palette", "colors.adw.css"),
            ("config/rofi/colors.rasi", "palette", "colors.rasi"),
            ("config/btop/themes/colors.btop.theme", "palette", "colors.btop.theme"),
            ("config/wlogout/appearance.css", "appearance", "wlogout.css"),
            ("config/gtk-3.0/appearance.css", "appearance", "gtk3.css"),
            ("config/gtk-4.0/appearance.css", "appearance", "gtk4.css"),
            ("config/rofi/appearance.rasi", "appearance", "rofi.rasi"),
            ("config/kitty/appearance.conf", "appearance", "kitty.conf"),
            (
                "config/nvim/lua/dotfiles-appearance.json",
                "appearance",
                "tokens.json",
            ),
        ):
            assert any(expected in path for path in paths), f"missing {expected}"
            assert any(
                expected in path and (base, target) == targets[path] for path in paths
            ), f"wrong base/target for {expected}"
        assert not any("config/ags/colors.css" in path for path in paths), (
            "v3: the AGS app reads state/current/appearance directly; there is "
            "no runtime pointer through the app tag"
        )

    def test_consumer_symlinks_are_followed_and_must_resolve(self) -> None:
        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]
        resolve_name = (
            "Check stable consumer links resolve through current/{palette,appearance}"
        )
        assert_name = (
            "Assert each stable consumer link names current/<base> and resolves"
        )
        assert resolve_name in names and assert_name in names
        assert names.index(resolve_name) < names.index(assert_name)
        stat = tasks[names.index(resolve_name)]
        assert _module_key(stat) == "ansible.builtin.stat"
        assert _module(stat).get("follow") is True
        assert str(stat.get("loop")) == "{{ verify_consumer_symlinks }}"
        check = tasks[names.index(assert_name)]
        that = " ".join(str(item) for item in _module(check).get("that", []))
        assert "verify_state_current_dir" in that
        assert "pair.1.item.base" in that
        assert "pair.1.item.target" in that
        assert "pair.0.stat.islnk" in that
        assert "pair.1.stat.isreg" in that
        assert "generations" in that
        assert "apps/" in that
        # BUG-011: each pair entry is a registered task-result dict. The loop
        # item (link path/base/target) lives under `.item`; reading it off the
        # result dict fails argument finalization on every host.
        fail_msg = str(_module(check).get("fail_msg", ""))
        assert "pair.1.item.path" in fail_msg
        assert "pair.1.item.base" in fail_msg
        assert "pair.1.item.target" in fail_msg
        assert "pair.1.path" not in fail_msg
        assert "pair.1.target" not in fail_msg


@pytest.mark.integration
class TestVerifyConsumerLinkRender:
    """BUG-011: run the stable consumer-link block for real.

    Structural assertions cannot catch an Ansible argument-finalization
    failure: the assert's ``fail_msg`` is rendered before the conditions run.
    These cases start at the two ``stat`` tasks and prove the assert renders
    cleanly on the passing topology and fails with the link path (never
    ``object of type 'dict'``) when a link is wrong or missing.
    """

    _PATH = _ANSIBLE_DIR / "playbooks" / "verify.yaml"
    _START = "Check stable consumer links (link metadata)"
    _ASSERT = "Assert each stable consumer link names current/<base> and resolves"

    def _run(self, install: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        return subprocess.run(
            [
                ansible_playbook,
                str(self._PATH),
                "-e",
                f"install_dir={install}",
                "-e",
                f"manifests_dir={manifests_dir()}",
                *_cli_tags_extra_vars(),
                "--start-at-task",
                self._START,
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )

    @staticmethod
    def _assert_clean_render(combined: str) -> None:
        assert "Finalization of task args" not in combined, combined[-5000:]
        assert "object of type 'dict'" not in combined, combined[-5000:]
        assert "has no attribute" not in combined, combined[-5000:]

    def test_passing_topology_renders_the_consumer_assert(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            install, _home, _bin_dir, env = _synthetic_verify_machine(Path(tmp))
            result = self._run(install, env)
            combined = result.stdout + result.stderr
            assert result.returncode == 0, combined[-5000:]
            assert self._ASSERT in combined, combined[-5000:]
            assert "All assertions passed" in combined, combined[-5000:]
            self._assert_clean_render(combined)

    @pytest.mark.parametrize("mutation", ["wrong-target", "missing"])
    def test_bad_link_fails_cleanly_and_names_the_link(
        self, mutation: str
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            install, _home, _bin_dir, env = _synthetic_verify_machine(Path(tmp))
            link = install / "config" / "rofi" / "colors.rasi"
            link.unlink()
            if mutation == "wrong-target":
                state_home = Path(env["XDG_STATE_HOME"])
                link.symlink_to(
                    state_home / "dotfiles" / "current" / "palette" / "colors.yaml"
                )
            result = self._run(install, env)
            combined = result.stdout + result.stderr
            assert result.returncode != 0, (
                f"verify must FAIL for a {mutation} stable consumer link; "
                "recap:\n" + combined[-5000:]
            )
            assert self._ASSERT in combined, combined[-5000:]
            assert "config/rofi/colors.rasi" in combined, combined[-5000:]
            assert "is not the provisioning-owned stable link" in combined, (
                "the failure must be the clean assert message; recap:\n"
                + combined[-5000:]
            )
            self._assert_clean_render(combined)

    @pytest.mark.parametrize(
        "mutation", ["missing", "dangling", "wrong-target", "generation-path"]
    )
    def test_bad_wlogout_appearance_link_fails_cleanly_and_names_the_link(
        self, mutation: str
    ) -> None:
        """W-2.5 negative locks: the wlogout sheet link must be present, resolve
        and name current/appearance/wlogout.css — not the palette, a missing
        file, a generation directory or an app tag."""
        with tempfile.TemporaryDirectory() as tmp:
            install, _home, _bin_dir, env = _synthetic_verify_machine(Path(tmp))
            link = install / "config" / "wlogout" / "appearance.css"
            link.unlink()
            state_home = Path(env["XDG_STATE_HOME"])
            current = state_home / "dotfiles" / "current"
            if mutation == "dangling":
                link.symlink_to(current / "appearance" / "missing.css")
            elif mutation == "wrong-target":
                link.symlink_to(current / "palette" / "colors.gtk.css")
            elif mutation == "generation-path":
                link.symlink_to(
                    current.resolve() / "appearance" / "wlogout.css"
                )
            result = self._run(install, env)
            combined = result.stdout + result.stderr
            assert result.returncode != 0, (
                f"verify must FAIL for a {mutation} wlogout appearance link; "
                "recap:\n" + combined[-5000:]
            )
            assert self._ASSERT in combined, combined[-5000:]
            assert "config/wlogout/appearance.css" in combined, combined[-5000:]
            assert "is not the provisioning-owned stable link" in combined, (
                "the failure must be the clean assert message; recap:\n"
                + combined[-5000:]
            )
            self._assert_clean_render(combined)

    @pytest.mark.parametrize(
        ("relative", "base", "target"),
        [
            ("config/gtk-3.0/appearance.css", "appearance", "gtk3.css"),
            ("config/gtk-4.0/appearance.css", "appearance", "gtk4.css"),
            ("config/rofi/appearance.rasi", "appearance", "rofi.rasi"),
            ("config/kitty/appearance.conf", "appearance", "kitty.conf"),
            (
                "config/nvim/lua/dotfiles-appearance.json",
                "appearance",
                "tokens.json",
            ),
        ],
    )
    @pytest.mark.parametrize(
        "mutation", ["missing", "dangling", "wrong-target", "generation-path"]
    )
    def test_bad_format_aware_appearance_link_fails_cleanly(
        self, relative: str, base: str, target: str, mutation: str
    ) -> None:
        """F-4.3: every GTK/rofi appearance link must be present, resolve and
        name current/appearance/<target> — never a generation or app-tag path.
        The rofi target is .rasi, not fake CSS."""
        with tempfile.TemporaryDirectory() as tmp:
            install, _home, _bin_dir, env = _synthetic_verify_machine(Path(tmp))
            link = install / relative
            link.unlink()
            state_home = Path(env["XDG_STATE_HOME"])
            current = state_home / "dotfiles" / "current"
            if mutation == "dangling":
                link.symlink_to(current / base / "missing-target")
            elif mutation == "wrong-target":
                link.symlink_to(current / "palette" / "colors.gtk.css")
            elif mutation == "generation-path":
                link.symlink_to(current.resolve() / base / target)
            result = self._run(install, env)
            combined = result.stdout + result.stderr
            assert result.returncode != 0, (
                f"verify must FAIL for a {mutation} {relative} link; recap:\n"
                + combined[-5000:]
            )
            assert self._ASSERT in combined, combined[-5000:]
            assert relative in combined, combined[-5000:]
            assert "is not the provisioning-owned stable link" in combined, (
                "the failure must be the clean assert message; recap:\n"
                + combined[-5000:]
            )
            self._assert_clean_render(combined)


class TestVerifyVars:
    _REQUIRED_KEYS = {
        "verify_xdg_config_home",
        "verify_xdg_state_home",
        "verify_xdg_cache_home",
        "verify_xdg_dirs",
        "verify_install_spine_dirs",
        "verify_install_spine_files",
        "verify_skins_dir",
        "verify_skins_manifests_dir",
        "verify_skins_templates_dir",
        "verify_skins_contracts_dir",
        "verify_skins_schema_file",
        "verify_skins_manifest_paths",
        "verify_skins_app_target_names",
        "verify_skins_non_app_targets",
        "verify_skins_target_names",
        "verify_skins_template_files",
        "verify_skins_template_paths",
        "verify_skins_token_paths",
        "verify_skins_token_placeholders",
        "verify_skins_contract_paths",
        "verify_skins_consumer_pointer_names",
        "verify_assets_configs_dirs",
        "verify_assets_desktop_paths",
        "verify_xdg_data_home",
        "verify_desktop_entry_files",
        "verify_weg_effects_path",
        "verify_asset_dirs",
        "verify_asset_files",
        "verify_system_binaries",
        "verify_cli_tools",
        "verify_cli_bin_dir",
        "verify_ags_always_on_instances",
        "verify_settings_files",
        "verify_settings_spine_keys",
        "verify_palette_files",
        "verify_state_current_dir",
        "verify_compositor_config_dirs",
        "verify_compositor_skeleton_files",
        "verify_icons_samples",
        "verify_gui_tools_app_files",
        "verify_consumer_symlinks",
        "verify_config_copies_targets",
        "verify_config_copy_content",
        "verify_managed_link_dirs",
        "verify_gtk_skeleton_files",
        "verify_rofi_config_path",
        "verify_btop_spine_dir",
        "verify_btop_config_path",
        "verify_btop_themes_dir",
        "verify_btop_theme_files",
        "verify_btop_theme_paths",
        "verify_btop_default_theme",
        "verify_btop_save_config_on_exit",
        "verify_itr_list_target",
        # BUG-004: the SDDM Wayland greeter needs a compositor; these mirror the
        # display_manager role's fixed system paths + pins.
        "verify_sddm_conf",
        "verify_sddm_display_server",
        "verify_sddm_compositor_command",
        "verify_greeter_compositor_packages",
        "verify_pixie_themedir",
        "verify_pixie_main_qml",
        "verify_pixie_repo_ref",
        "verify_secret_service_dbus_file",
    }

    def test_vars_parse_with_required_keys(self) -> None:
        data = _vars()
        assert self._REQUIRED_KEYS.issubset(set(data))

    def test_assets_pin_mirrors_the_manifest(self) -> None:
        """AD-6: verify's pin mirror equals `assets.tag`, and the class dirs are
        the six class names under the tag dir."""
        data = _vars()
        manifest = yaml.safe_load(
            (
                composition_root() / "dotfiles" / "provisioning" / "assets.yaml"
            ).read_text()
        )
        assert str(data["verify_assets_pinned_tag"]) == manifest["assets"]["tag"]
        assert str(data["verify_assets_pinned_file"]) == "{{ verify_assets_dir }}/pinned"
        dirs = [str(item) for item in data["verify_assets_class_dirs"]]
        assert len(dirs) == 6
        for name in ("icons", "templates", "configs", "content", "desktop", "skins"):
            assert f"{{{{ verify_assets_tag_dir }}}}/{name}" in dirs

    def test_skins_targets_are_derived_not_listed(self) -> None:
        """The ten-name hand list is gone: app targets derive from the ONE app
        list (`configDir`), non-app targets from the skin class's declared
        `frozen.non_app_targets`, and one rule appends the template suffix."""
        data = _vars()
        for key in (
            "verify_skins_app_target_names",
            "verify_skins_non_app_targets",
            "verify_skins_target_names",
            "verify_skins_template_files",
        ):
            assert isinstance(data[key], str), f"{key} must be a derived expression"
        app_names = str(data["verify_skins_app_target_names"])
        assert "verify_ags_apps_document.apps" in app_names
        assert "configDir" in app_names
        non_app = str(data["verify_skins_non_app_targets"])
        assert "'frozen'" in non_app
        assert "non_app_targets" in non_app
        assert "verify_skins_schema_file" in non_app
        assert "verify_skins_app_target_names" in str(data["verify_skins_target_names"])
        assert "verify_skins_non_app_targets" in str(data["verify_skins_target_names"])
        assert "verify_skins_target_names" in str(data["verify_skins_template_files"])
        assert ".gtk.css.j2" in str(data["verify_skins_template_files"])
        # No list anywhere in the role vars may enumerate a CSS target.
        for key, value in data.items():
            if isinstance(value, list):
                assert not any(
                    str(item).endswith(".gtk.css.j2") for item in value
                ), f"{key} still holds a hand-written CSS target list"

    def test_skins_derivation_adds_an_eighth_app_target(self, tmp_path: Path) -> None:
        """Prove the rule: an eighth app in the app list yields its target with
        no list edit (renders the production expressions, not a copy)."""
        from ansible.parsing.dataloader import DataLoader
        from ansible.template import Templar, trust_as_template

        data = _vars()
        schema = tmp_path / "schema.json"
        schema.write_text(
            json.dumps({"frozen": {"non_app_targets": list(_SKIN_NON_APP_TARGETS)}})
        )
        apps = yaml.safe_load(_composition_apps_file().read_text())
        apps["apps"].append(
            {
                "app": "newness",
                "configDir": "ags-newness",
                "owner": "standalone",
            }
        )
        variables: dict[str, object] = {
            "verify_ags_apps_document": apps,
            "verify_skins_schema_file": str(schema),
        }
        for key in (
            "verify_skins_app_target_names",
            "verify_skins_non_app_targets",
            "verify_skins_target_names",
            "verify_skins_template_files",
        ):
            templar = Templar(loader=DataLoader(), variables=variables)
            variables[key] = templar.template(trust_as_template(str(data[key])))
        targets = variables["verify_skins_template_files"]
        assert "ags-newness.gtk.css.j2" in targets
        assert set(targets) == {
            f"{item['configDir']}.gtk.css.j2" for item in apps["apps"]
        } | {f"{name}.gtk.css.j2" for name in _SKIN_NON_APP_TARGETS}

    def test_skins_pin_is_v121_with_the_v0140_contract_and_manifests(self) -> None:
        """REQ-043: assets v1.5.0 ships five manifests and two class artifacts;
        the accepted contract tag is tracked separately at v0.14.0."""
        data = _vars()
        assert str(data["verify_assets_pinned_tag"]) == "v1.5.0"
        assert str(data["verify_skins_expected_contract_tag"]) == "v0.14.0"
        assert [str(item) for item in data["verify_skins_manifest_names"]] == [
            "glass",
            "flat",
            "paper",
            "terminal",
            "terminal-host",
        ]
        assert [str(item) for item in data["verify_skins_artifact_files"]] == [
            "rofi.rasi.j2",
            "kitty.conf.j2",
        ]
        assert "verify_skins_template_files + verify_skins_artifact_files" in str(
            data["verify_skins_template_paths"]
        )
        assert "verify_skins_templates_dir" in str(
            data["verify_skins_template_paths"]
        )
        assert len(data["verify_skins_token_paths"]) == 72
        for overlay_path in (
            "surface.overlay.bg",
            "surface.overlay.border",
            "surface.overlay.border-width",
            "surface.overlay.radius",
            "surface.overlay.padding",
            "surface.overlay.shadow",
            "surface.overlay.blur",
        ):
            assert overlay_path in data["verify_skins_token_paths"], overlay_path
        assert "surface.window.border-width" in data["verify_skins_token_paths"]
        assert "surface.window.opacity" in data["verify_skins_token_paths"]
        assert "surface.panel.border-width" in data["verify_skins_token_paths"]
        assert "hairline-w" not in data["verify_skins_token_paths"]
        placeholders = yaml.safe_load(
            render_pin(
                data["verify_skins_token_placeholders"],
                verify_skins_token_paths=data["verify_skins_token_paths"],
            )
        )
        assert "SKIN_SURFACE_WINDOW_OPACITY" in placeholders
        assert "SKIN_SURFACE_PANEL_BG" in placeholders
        assert "SKIN_SURFACE_PANEL_BORDER_WIDTH" in placeholders
        assert "SKIN_HAIRLINE_W" not in placeholders
        assert [str(item) for item in data["verify_skins_contract_files"]] == [
            "PIN",
            "appearance-manifest.schema.json",
            "appearance-json.schema.json",
            "appearance-artifact.schema.json",
            "generation-manifest.schema.json",
            "skin-token.schema.json",
            "skin-manifest.schema.json",
            "skin-json.schema.json",
        ]

    def test_wlogout_appearance_import_is_verified_last(self) -> None:
        """W-2.6: verify reads the rendered static sheet and proves the
        generated appearance import is LAST (same-specificity paint wins the
        cascade) while the palette import stays first."""
        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]
        check_name = (
            "Check rendered wlogout style.css imports the generated appearance "
            "sheet last"
        )
        assert_name = "Assert rendered wlogout style.css imports appearance.css last"
        assert check_name in names and assert_name in names
        check = tasks[names.index(check_name)]
        assert _module_key(check) == "ansible.builtin.command"
        script = "\n".join(str(part) for part in _module(check)["argv"])
        assert "appearance.css" in script and "imports[-1]" in script
        assert check.get("changed_when") is False
        assert check.get("failed_when") is False
        assert check.get("when") == "not ansible_check_mode"
        assertion = tasks[names.index(assert_name)]
        assert _module_key(assertion) == "ansible.builtin.assert"
        assert "verify_wlogout_appearance_import.rc == 0" in str(
            _module(assertion).get("that")
        )
        assert assertion.get("when") == "not ansible_check_mode"

    def test_wlogout_legacy_template_path_is_the_spine_residue(self) -> None:
        """S3: the probe points at the SPINE copy a pre-S3 `config_copies` run left
        behind, never at the corpus or the repo tree."""
        value = str(_vars()["verify_wlogout_legacy_template_path"])
        assert value == "{{ install_dir | trim }}/config/wlogout/style.css.tpl", (
            "the residue is <spine>/config/wlogout/style.css.tpl; a different path "
            "would verify a file nothing writes and miss the one the prune removes"
        )
        assert "dotfiles/config" not in value

    def test_zsh_legacy_template_path_is_the_spine_residue(self) -> None:
        """S3: the probe points at the SPINE `.zshrc.j2` a pre-S3 `config_copies`
        run left behind, never at the corpus or the repo tree."""
        value = str(_vars()["verify_zsh_legacy_template_path"])
        assert value == "{{ install_dir | trim }}/config/zsh/.zshrc.j2", (
            "the residue is <spine>/config/zsh/.zshrc.j2; a different path "
            "would verify a file nothing writes and miss the one the prune removes"
        )
        assert "dotfiles/config" not in value

    def test_xdg_config_home_honors_xdg_and_defaults_to_home(self) -> None:
        """The check targets must resolve to the SAME location the filesystem
        role (2.5) created: honors $XDG_CONFIG_HOME with the spec default
        `{{ ansible_facts.env.HOME }}/.config` via ansible_facts.env (F4 lock)."""
        data = _vars()
        value = str(data["verify_xdg_config_home"])
        assert "ansible_facts.env.XDG_CONFIG_HOME" in value
        assert "ansible_facts.env.HOME" in value
        assert "{{ ansible_env." not in value, "F4 lock: never the top-level ansible_env fact"

    def test_install_spine_dirs_parity_with_filesystem(self) -> None:
        """Parity lock: verify_install_spine_dirs mirrors filesystem_spine_dirs
        EXACTLY — if the spine changes, verify must change (a divergence would
        make verify check the wrong layout)."""
        data = _vars()
        spine = list(data["verify_install_spine_dirs"])
        filesystem_spine = list(_sibling_vars("filesystem")["filesystem_spine_dirs"])
        assert spine == filesystem_spine, (
            "verify_install_spine_dirs must be parity-EXACT with "
            "filesystem_spine_dirs (the test locks exact set equality)"
        )

    def test_settings_files_parity_with_settings_role(self) -> None:
        """Parity lock: verify_settings_files dests mirror the settings role's
        settings_files dests EXACTLY — verify must check the SAME rendered
        files settings renders. config-in-spine (2026-08-16): both roles
        render into <install>/config/<tool>/settings.toml, but verify spells
        the seam as {{ install_dir | trim }}/config/... while settings reaches
        the same place via {{ settings_spine_config_dir }} (which IS
        install_dir/config). The parity contract is therefore the full relative
        layout after the Jinja var expression AND the leading config/ root —
        NOT just the tool-dir tail (review finding 2026-08-13: a root change
        like /etc/... would slip through a tail-only comparison)."""
        data = _vars()
        verify_dests = [str(f["dest"]) for f in data["verify_settings_files"]]
        settings_dests = [str(f["dest"]) for f in _sibling_vars("settings")["settings_files"]]

        def relative_path(dest: str) -> str:
            """Strip the `{{ <role>_<var> }}` seam expression and the leading
            `config/` root (verify reaches it as install_dir/config/<tool>,
            settings as settings_spine_config_dir/<tool>) and compare the full
            remainder — a divergence in the sub-layout (tool dir or filename)
            fails the parity."""
            assert "}}" in dest, f"dest {dest!r} must be Jinja-var-prefixed"
            rest = dest.split("}}", 1)[1].lstrip("/")
            if rest.startswith("config/"):
                rest = rest[len("config/") :]
            return rest

        assert [relative_path(d) for d in verify_dests] == [
            relative_path(d) for d in settings_dests
        ], (
            "verify_settings_files dests must be parity-EXACT with the settings "
            "role's settings_files dests (same full relative layout under "
            "<install>/config/)"
        )

    def test_settings_spine_keys_parity_with_settings_templates(self) -> None:
        """Parity lock (review finding 2026-08-13): each dotted key in
        verify_settings_spine_keys must appear as a path-bearing assignment in
        the matching settings template — if the settings role (2.11) renames a
        spine key, the verify gate must change in lockstep (the extraction
        task would otherwise silently read the wrong key). The dotted key is
        the TOML section + key name (e.g. [output] directory → output.directory)."""
        data = _vars()
        keys = data["verify_settings_spine_keys"]
        assert set(keys) == {"weg", "itr", "tpr"}
        for name, dotted_keys in keys.items():
            template = (
                _ANSIBLE_DIR / "roles" / "settings" / "templates" / f"{name}-settings.toml.j2"
            )
            assert template.is_file(), f"missing settings template {template}"
            dotted = {str(k) for k in dotted_keys}

            section = ""
            assigned: set[str] = set()
            for line in template.read_text().splitlines():
                line = line.strip()
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1].strip()
                    continue
                if "=" in line:
                    key = line.split("=", 1)[0].strip()
                    if "install_dir" in line or "settings_xdg_" in line:
                        assigned.add(f"{section}.{key}")

            assert dotted <= assigned, (
                f"verify_settings_spine_keys[{name}] {dotted - assigned} not found "
                f"as path-bearing assignments in {template.name}; found {assigned}"
            )

    def test_settings_spine_keys_values_are_dotted_toml_paths(self) -> None:
        """The extraction keys must be dotted TOML key paths (section.key), not
        raw paths — the extraction task walks them into the parsed settings
        dict."""
        data = _vars()
        for name, dotted_keys in data["verify_settings_spine_keys"].items():
            for dotted in dotted_keys:
                value = str(dotted)
                assert "." in value and not value.startswith("{{"), (
                    f"verify_settings_spine_keys[{name}] entry {value!r} must be a "
                    "dotted TOML key path, not a rendered path"
                )

    def test_config_copies_targets_parity_with_manifest(self) -> None:
        """Parity lock: verify_config_copies_targets mirrors the config-copies
        manifest entries EXACTLY (criterion 9 — the real-dir check covers one
        per manifest entry)."""
        data = _vars()
        role_targets = [str(item) for item in data["verify_config_copies_targets"]]
        manifest_targets = [str(e["target"]) for e in _manifest_entries()]
        assert role_targets == manifest_targets, (
            "verify_config_copies_targets must be parity-EXACT with "
            "dotfiles/provisioning/config-copies.yaml entries"
        )

    def test_assets_configs_dirs_are_the_config_role_sources(self) -> None:
        """S2: `verify_assets_configs_dirs` names the configs subdirectories the
        two roles copy FROM. Locked offline to their registered sources (the
        assets catalog itself is in the pinned repo, not in this checkout):
        the union of the compositor skeletons' class subdirs and the
        config-copies entry names must equal the verify list."""
        data = _vars()
        verified = {
            str(path).rsplit("/configs/", 1)[1]
            for path in data["verify_assets_configs_dirs"]
        }
        compositor = _sibling_vars("compositor_configs")
        copy = _sibling_vars("config_copies")
        sources = {
            str(entry["source"]).split("}}/", 1)[1].split("/", 1)[0]
            for entry in compositor["compositor_configs_skeleton_files"]
        } | {str(entry["name"]) for entry in copy["config_copies_entries"]}
        assert verified == sources, (
            "verify_assets_configs_dirs must name every configs subdir the roles "
            f"read; only-in-verify={verified - sources} missing={sources - verified}"
        )

    def test_assets_desktop_paths_cover_the_desktop_class_sources(self) -> None:
        """S4: `verify_assets_desktop_paths` names the desktop pieces the
        compositor_configs role reads. The class dir exists in every tag since
        v0.1.0 (empty until v0.5.0), so the subdirs + contract + script are what
        prove the pin is the tag that ships them."""
        data = _vars()
        verified = {
            str(path).split("/desktop/", 1)[1]
            for path in data["verify_assets_desktop_paths"]
        }
        assert verified == {
            "applications",
            "scripts",
            "scripts/toggle-touchpad",
            "desktop.yaml",
        }, verified
        assert all(
            "{{ verify_assets_tag_dir }}" in str(path)
            for path in data["verify_assets_desktop_paths"]
        ), "every desktop path must derive from the pinned tag dir"

    def test_desktop_entry_files_mirror_the_deploy_set(self) -> None:
        """AD-10 layer 3 is the DEPLOYED set: verify's list must be exactly the
        `file` list the compositor_configs role deploys, or a new corpus entry
        could land on disk with no verify assertion."""
        data = _vars()
        verified = sorted(
            str(path).rsplit("/applications/", 1)[1]
            for path in data["verify_desktop_entry_files"]
        )
        deployed = sorted(
            str(entry["file"])
            for entry in _sibling_vars("compositor_configs")[
                "compositor_configs_desktop_entries"
            ]
        )
        assert verified == deployed, (
            "verify_desktop_entry_files must mirror the deploy set; "
            f"only-in-verify={set(verified) - set(deployed)} "
            f"missing={set(deployed) - set(verified)}"
        )

    def test_desktop_entry_dir_derives_from_verify_xdg_data_home(self) -> None:
        """The deployed entries live under $XDG_DATA_HOME/applications; the var
        must resolve exactly like compositor_configs_xdg_data_home (F4 lock:
        ansible_facts.env, never the deprecated top-level ansible_env fact)."""
        data = _vars()
        value = str(data["verify_xdg_data_home"])
        assert "ansible_facts.env.XDG_DATA_HOME" in value
        assert "ansible_facts.env.HOME" in value
        assert "'/.local/share'" in value
        assert "{{ ansible_env." not in value
        for path in data["verify_desktop_entry_files"]:
            assert str(path).startswith(
                "{{ verify_xdg_data_home | trim }}/applications/"
            ), path

    def test_bin_scripts_cover_every_keybind_invoked_launcher(self) -> None:
        """AD-10 layer 3: every script/launcher a Hyprland keybind invokes exists
        and is executable. The seven names are the `exec_cmd` targets in
        `configs/hypr/keybindings.lua`; the six wrappers are cli_tools-rendered
        and `toggle-touchpad` is the corpus script (AD-10 scope boundary)."""
        data = _vars()
        names = {str(path).rsplit("/", 1)[1] for path in data["verify_bin_scripts"]}
        assert names == {
            "rofi-ui",
            "capture-ui",
            "clipboard-ui",
            "wallpaper-selector-ui",
            "icon-color-mapping-editor",
            "btop-theme-studio",
            "toggle-touchpad",
            "ags-run-locked",
        }, names

    def test_palette_files_match_cache_artifacts(self) -> None:
        """Criterion 6 (Epic 4 current-only): the palette files check is
        exactly the cache palette artifacts (conf/yaml/gtk.css/adw.css/
        sequences/kitty) — NOT json/sh (no consumer). These are the artifact
        names the runtime writes into cache/palettes/<ph>/
        (shared-data-contract), mirrored here so verify checks what the runtime
        produces."""
        data = _vars()
        assert [str(f) for f in data["verify_palette_files"]] == [
            "colors.conf",
            "colors.yaml",
            "colors.gtk.css",
            "colors.adw.css",
            "colors.sequences",
            "colors.kitty",
        ]

    def test_state_current_dir_derived_from_verify_xdg_state_home(self) -> None:
        """Story 1.12 AC 4: verify_state_current_dir is <state>/dotfiles/
        current (AD-5) DERIVED from the existing verify_xdg_state_home var —
        no duplicate XDG resolution may be introduced."""
        data = _vars()
        value = str(data["verify_state_current_dir"])
        assert value == "{{ verify_xdg_state_home | trim }}/dotfiles/current", (
            "verify_state_current_dir must derive from verify_xdg_state_home "
            "(trim lock) — never a second ansible_facts.env.XDG_STATE_HOME read"
        )
        assert "ansible_facts.env.XDG_STATE_HOME" not in value

    def test_cli_tools_are_weg_itr_tpr_runtime(self) -> None:
        data = _vars()
        assert [str(c) for c in data["verify_cli_tools"]] == [
            "weg",
            "itr",
            "tpr",
            "dotfiles-runtime",
        ]

    def test_itr_pin_mirrors_the_manifest(self) -> None:
        """AD-11/REQ-014: verify no longer carries independent literal pins —
        every CLI leg derives from `cli_tools_tags`, the fact the `cli_tools`
        role publishes from the composition manifest, so a wrong-tag install
        cannot hide behind a green `command -v` and a composition pin bump
        moves verify with it. The checkout path shape is
        <install>/cli-tools/<name>/<tag> (AD-10), the pin record sits next to
        the checkout, and the contract token equals the tag without its `v`."""
        data = _vars()
        tags = cli_tool_tags()
        assert (
            str(data["verify_cli_tools_checkout_root"])
            == "{{ install_dir | trim }}/cli-tools"
        )
        assert str(data["verify_itr_version"]) == "{{ cli_tools_tags.itr }}", (
            "verify_itr_version must DERIVE from the cli_tools_tags fact, not "
            f"carry a literal; got {data['verify_itr_version']!r}"
        )
        assert render_pin(data["verify_itr_version"]) == tags["itr"]
        assert str(data["verify_itr_checkout"]) == (
            "{{ verify_cli_tools_checkout_root }}/itr/{{ verify_itr_version }}"
        )
        assert str(data["verify_itr_pin_file"]) == (
            "{{ verify_cli_tools_checkout_root }}/itr/pinned"
        )
        # REQ-076: itr's contract token is its OWN pinned cli-invocation-contract
        # (pyproject), which no longer tracks the itr tag. Mirror it literally.
        assert str(data["verify_itr_contract_version"]) == "0.2.0"

        # REQ-014: the role reads this manifest at run time; the fact the later
        # roles consume is exactly its name→tag mapping. Rendering the derived
        # vars with that fact must reproduce the manifest pins.
        manifest = yaml.safe_load(
            (_REPO_ROOT / "dotfiles" / "provisioning" / "cli-tools.yaml").read_text()
        )
        pinned = [
            entry
            for entry in manifest["entries"]
            if "repo" in entry or "tag" in entry
        ]
        assert [(entry["name"], entry["tag"]) for entry in pinned] == [
            ("weg", render_pin(data["verify_weg_version"])),
            ("itr", render_pin(data["verify_itr_version"])),
            ("tpr", render_pin(data["verify_tpr_version"])),
            ("dotfiles-runtime", render_pin(data["verify_runtime_version"])),
        ], "rendered verify_*_version must equal the manifest pins the role installs"
        role_vars = _sibling_vars("cli_tools")
        assert str(role_vars["cli_tools_checkout_root"]) == str(
            data["verify_cli_tools_checkout_root"]
        )

    def test_runtime_pin_is_asserted_by_execution(self) -> None:
        """REQ-002: the runtime has no `--version` flag and no contract token,
        so verify uses the `version` subcommand and asserts the exact tool
        version (the tag without its leading `v`, derived from
        `cli_tools_tags['dotfiles-runtime']`)."""
        data = _vars()
        tags = cli_tool_tags()
        assert str(data["verify_runtime_version"]) == (
            "{{ cli_tools_tags['dotfiles-runtime'] }}"
        ), "verify_runtime_version must DERIVE from the cli_tools_tags fact"
        assert render_pin(data["verify_runtime_version"]) == tags["dotfiles-runtime"]
        assert "cli_tools_tags" in str(data["verify_runtime_tool_version"])
        assert render_pin(data["verify_runtime_tool_version"]) == tags[
            "dotfiles-runtime"
        ].removeprefix("v")
        assert str(data["verify_runtime_checkout"]) == (
            "{{ verify_cli_tools_checkout_root }}/dotfiles-runtime/"
            "{{ verify_runtime_version }}"
        )
        assert str(data["verify_runtime_pin_file"]) == (
            "{{ verify_cli_tools_checkout_root }}/dotfiles-runtime/pinned"
        )

        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]
        stat_name = "Check the pinned dotfiles-runtime checkout and its pin record"
        assert stat_name in names
        stat_task = tasks[names.index(stat_name)]
        assert _module_key(stat_task) == "ansible.builtin.stat"
        loop = str(stat_task.get("loop"))
        assert "verify_runtime_checkout" in loop and "verify_runtime_pin_file" in loop

        version_name = "Read the installed dotfiles-runtime version"
        assert version_name in names
        version_task = tasks[names.index(version_name)]
        argv = _module(version_task).get("argv")
        assert isinstance(argv, list)
        assert argv[0].endswith("/dotfiles-runtime") and argv[1] == "version"

        assert_name = (
            "Assert the dotfiles-runtime checkout is the pinned tag and reports "
            "the pinned version"
        )
        assert assert_name in names
        that = str(_module(tasks[names.index(assert_name)]).get("that"))
        assert "verify_runtime_checkout is search(verify_runtime_version)" in that
        assert "b64decode | trim == verify_runtime_version" in that
        assert "verify_runtime_version_check.rc == 0" in that
        assert (
            "verify_runtime_version_check.stdout | trim == verify_runtime_tool_version"
            in that
        )

    def test_weg_pin_and_image_are_asserted_by_execution(self) -> None:
        """AD-7/AD-11: weg is the first container-mode CLI on a pin, so verify
        must assert the checkout, the pin record, the contract token AND the
        image at the tag-qualified reference — `weg-<engine>:<tag>`, never
        `latest`. `engine image inspect` (shared by podman and docker) exits
        nonzero for a missing tag, so an image left at the old pin fails."""
        data = _vars()
        tags = cli_tool_tags()
        assert str(data["verify_weg_version"]) == "{{ cli_tools_tags.weg }}", (
            "verify_weg_version must DERIVE from the cli_tools_tags fact"
        )
        assert render_pin(data["verify_weg_version"]) == tags["weg"]
        assert str(data["verify_weg_checkout"]) == (
            "{{ verify_cli_tools_checkout_root }}/weg/{{ verify_weg_version }}"
        )
        assert str(data["verify_weg_pin_file"]) == (
            "{{ verify_cli_tools_checkout_root }}/weg/pinned"
        )
        assert "cli_tools_tags" in str(data["verify_weg_contract_version"])
        assert render_pin(data["verify_weg_contract_version"]) == tags["weg"].removeprefix(
            "v"
        )
        assert str(data["verify_weg_image_name"]) == "weg"
        reference = str(data["verify_weg_image_reference"])
        assert "container_runtime_engine" in reference, (
            "the image reference must use the DECLARED engine the build used"
        )
        assert "verify_weg_version" in reference and "latest" not in reference, (
            "the image reference must be the pin, never `latest` (AD-7)"
        )

        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]

        stat_name = "Check the pinned weg checkout and its pin record"
        assert stat_name in names, f"missing task {stat_name!r}"
        stat_task = tasks[names.index(stat_name)]
        assert _module_key(stat_task) == "ansible.builtin.stat"
        loop = str(stat_task.get("loop"))
        assert "verify_weg_checkout" in loop and "verify_weg_pin_file" in loop

        image_name = "Check the pinned weg image exists at the tag-qualified reference"
        assert image_name in names, f"missing task {image_name!r}"
        image_task = tasks[names.index(image_name)]
        assert _module_key(image_task) == "ansible.builtin.command"
        argv = _module(image_task).get("argv")
        assert isinstance(argv, list)
        assert argv[0] == "{{ container_runtime_engine }}"
        assert argv[1:3] == ["image", "inspect"], (
            "podman and docker share `image inspect`; a missing tag exits nonzero"
        )
        assert argv[3] == "{{ verify_weg_image_reference }}"
        assert image_task.get("changed_when") is False
        assert image_task.get("failed_when") is False
        assert image_task.get("when") == "not ansible_check_mode"

        assert_name = (
            "Assert the weg checkout, pin, contract and image are the pinned tag"
        )
        assert assert_name in names, f"missing task {assert_name!r}"
        assert_task = tasks[names.index(assert_name)]
        assert _module_key(assert_task) == "ansible.builtin.assert"
        that = str(_module(assert_task).get("that"))
        assert "verify_weg_checkout_checks.results[0].stat.isdir" in that
        assert "verify_weg_checkout_checks.results[1].stat.isreg" in that
        assert "verify_weg_checkout is search(verify_weg_version)" in that
        assert "b64decode | trim == verify_weg_version" in that
        assert "'contract ' ~ verify_weg_contract_version" in that
        assert "verify_weg_image_check.rc == 0" in that, (
            "the image existence check must be asserted, not merely registered"
        )
        assert assert_task.get("when") == "not ansible_check_mode"
        assert names.index(stat_name) < names.index(assert_name)

    def test_weg_image_tag_mirrors_the_manifest_and_settings_render(self) -> None:
        """The pin has one source (the manifest) and two sanctioned mirrors
        besides this role's copy: the settings render var and the `weg` entry
        in the role. All four must agree, or a bump could build one tag and
        render another (AD-7)."""
        manifest = yaml.safe_load(
            (_REPO_ROOT / "dotfiles" / "provisioning" / "cli-tools.yaml").read_text()
        )
        weg = next(e for e in manifest["entries"] if e.get("name") == "weg")
        settings_vars = yaml.safe_load(
            (_ROLES_DIR.parent / "settings" / "vars" / "main.yml").read_text()
        )
        assert render_pin(_vars()["verify_weg_version"]) == str(weg["tag"])
        assert render_pin(settings_vars["settings_weg_image_tag"]) == str(weg["tag"])

    def test_tpr_pin_and_all_three_images_are_asserted_by_execution(self) -> None:
        """REQ-010: tpr's checkout, pin record, package version and all three
        tag-qualified images (base + matugen/native) must be asserted by
        execution. tpr prints no contract token, so the executable handshake is
        the exact package version; the recorded `verify_tpr_contract_version`
        derives as the tag without its leading `v`."""
        data = _vars()
        tags = cli_tool_tags()
        assert str(data["verify_tpr_version"]) == "{{ cli_tools_tags.tpr }}", (
            "verify_tpr_version must DERIVE from the cli_tools_tags fact"
        )
        assert render_pin(data["verify_tpr_version"]) == tags["tpr"]
        assert str(data["verify_tpr_checkout"]) == (
            "{{ verify_cli_tools_checkout_root }}/tpr/"
            "{{ verify_tpr_version }}"
        )
        assert str(data["verify_tpr_pin_file"]) == (
            "{{ verify_cli_tools_checkout_root }}/tpr/pinned"
        )
        assert "cli_tools_tags" in str(data["verify_tpr_contract_version"]), (
            "tpr's recorded invocation contract must derive from its pin"
        )
        assert render_pin(data["verify_tpr_contract_version"]) == tags[
            "tpr"
        ].removeprefix("v")
        assert str(data["verify_tpr_image_prefix"]) == "tpr"
        references = [str(r) for r in data["verify_tpr_image_references"]]
        assert len(references) == 3, (
            "tpr builds base + one image per shipped engine (matugen, native)"
        )
        for suffix in ("base", "matugen", "native"):
            assert any(
                f"verify_tpr_image_prefix }}}}-{suffix}-" in ref for ref in references
            ), f"missing the {suffix} image reference"
        for ref in references:
            assert "container_runtime_engine" in ref, (
                "every reference must use the DECLARED engine the build used"
            )
            assert "verify_tpr_version" in ref and "latest" not in ref, (
                "every reference must be the pin, never `latest` (AD-7)"
            )

        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]

        stat_name = "Check the pinned tpr checkout and its pin record"
        assert stat_name in names, f"missing task {stat_name!r}"
        stat_task = tasks[names.index(stat_name)]
        assert _module_key(stat_task) == "ansible.builtin.stat"
        loop = str(stat_task.get("loop"))
        assert "verify_tpr_checkout" in loop and "verify_tpr_pin_file" in loop

        version_name = "Read the installed tpr version"
        assert version_name in names, f"missing task {version_name!r}"
        version_task = tasks[names.index(version_name)]
        argv = _module(version_task).get("argv")
        assert isinstance(argv, list)
        assert argv[0].endswith("/tpr") and argv[1] == "--version"

        image_name = "Check every pinned tpr image exists at its tag-qualified reference"
        assert image_name in names, f"missing task {image_name!r}"
        image_task = tasks[names.index(image_name)]
        assert _module_key(image_task) == "ansible.builtin.command"
        image_argv = _module(image_task).get("argv")
        assert isinstance(image_argv, list)
        assert image_argv[0] == "{{ container_runtime_engine }}"
        assert image_argv[1:3] == ["image", "inspect"]
        assert image_argv[3] == "{{ item }}"
        assert str(image_task.get("loop")) == "{{ verify_tpr_image_references }}"
        assert image_task.get("changed_when") is False
        assert image_task.get("failed_when") is False
        assert image_task.get("when") == "not ansible_check_mode"

        assert_name = (
            "Assert the tpr checkout, pin, version and all three images are the pinned tag"
        )
        assert assert_name in names, f"missing task {assert_name!r}"
        assert_task = tasks[names.index(assert_name)]
        assert _module_key(assert_task) == "ansible.builtin.assert"
        that = str(_module(assert_task).get("that"))
        assert "verify_tpr_checkout_checks.results[0].stat.isdir" in that
        assert "verify_tpr_checkout_checks.results[1].stat.isreg" in that
        assert "verify_tpr_checkout is search(verify_tpr_version)" in that
        assert "b64decode | trim == verify_tpr_version" in that
        assert "verify_tpr_version_check.stdout | trim ==" in that
        assert "verify_tpr_image_checks.results" in that
        assert assert_task.get("when") == "not ansible_check_mode"
        assert names.index(stat_name) < names.index(assert_name)
        assert names.index(image_name) < names.index(assert_name)

    def test_tpr_settings_and_templates_are_verified(self) -> None:
        """REQ-010: the rendered tpr settings file and the deployed template
        catalog are named by verify (settings parse + non-empty derivation
        input), so a missing render/deploy cannot pass the gate."""
        data = _vars()
        assert {str(f["name"]) for f in data["verify_settings_files"]} == {
            "weg",
            "itr",
            "tpr",
        }
        tpr_file = next(
            f for f in data["verify_settings_files"] if str(f["name"]) == "tpr"
        )
        assert str(tpr_file["dest"]) == (
            "{{ install_dir | trim }}/config/theme-producer/settings.toml"
        )
        assert "config/theme-producer/templates" in [
            str(d) for d in data["verify_derivation_template_dirs"]
        ], "the tpr catalog must be asserted NON-EMPTY (a derivation input)"
        assert "config/theme-producer/templates" in [
            str(d) for d in data["verify_asset_dirs"]
        ]
        assert "theme-producer" in [str(d) for d in data["verify_managed_link_dirs"]]

    def test_tpr_image_tag_mirrors_the_manifest_and_settings_render(self) -> None:
        """One pin source (the manifest, read by `cli_tools` at run time) and the
        settings/verify mirrors must agree, or a bump could build one tag and
        render another."""
        manifest = yaml.safe_load(
            (_REPO_ROOT / "dotfiles" / "provisioning" / "cli-tools.yaml").read_text()
        )
        tpr = next(e for e in manifest["entries"] if e.get("name") == "tpr")
        settings_vars = yaml.safe_load(
            (_ROLES_DIR.parent / "settings" / "vars" / "main.yml").read_text()
        )
        assert render_pin(_vars()["verify_tpr_version"]) == str(tpr["tag"])
        assert render_pin(settings_vars["settings_tpr_image_tag"]) == str(tpr["tag"])

    def test_notifd_binding_packages_pin_libastal_notifd(self) -> None:
        """Implementation gate (capture-notifications): verify pins the
        AstalNotifd binding package the overlay imports — mirror of the
        packages role's aur_packages entry."""
        data = _vars()
        assert [str(p) for p in data["verify_notifd_binding_packages"]] == [
            "libastal-notifd-git"
        ]

    def test_astal_wp_binding_package_pins_wireplumber(self) -> None:
        """Implementation gate (add-ags-settings-panel): verify pins the AstalWp
        binding package the settings panel imports for audio routing — mirror of
        the packages role's aur_packages entry. Bluetooth needs no Astal binding
        (the panel talks BlueZ D-Bus directly)."""
        data = _vars()
        assert [str(p) for p in data["verify_astal_wp_binding_packages"]] == [
            "libastal-wireplumber-git",
        ]

    def test_bluetooth_service_and_backlight_binary_are_pinned(self) -> None:
        """The settings panel's Bluetooth control needs the BlueZ unit enabled,
        and its Display slider drives brightnessctl — pin both so a rename is
        caught here rather than at runtime."""
        data = _vars()
        assert str(data["verify_bluetooth_service"]) == "bluetooth.service"
        assert str(data["verify_backlight_binary"]) == "brightnessctl"

    def test_ags_always_on_instances_are_derived_from_the_app_list(self) -> None:
        """The always-on set has ONE source: the composition app list's
        `launch: always` entries. The session cannot afford to lose the bar or
        the notification overlay (the overlay is the only notification daemon
        once dunst is masked), so verify derives the gate from the same list
        ags_apps_units starts from."""
        tasks = _load_tasks()
        derive = [
            task
            for task in tasks
            if "verify_ags_always_on_instances" in str(task.get("ansible.builtin.set_fact", ""))
        ]
        assert derive, "verify must derive verify_ags_always_on_instances"
        fact = str(derive[0]["ansible.builtin.set_fact"]["verify_ags_always_on_instances"])
        assert "launch', 'equalto', 'always'" in fact
        assert "map(attribute='instance')" in fact
        # The static var stays empty so an absent/legacy list fails loud.
        assert _vars()["verify_ags_always_on_instances"] == []

    def test_audio_user_units_are_pinned(self) -> None:
        """add-pipewire-audio-control: the audio bar/popup read the graph via
        AstalWp over WirePlumber, so the PipeWire user units must be enabled
        globally — pin the unit set so a rename or a dropped unit is caught
        here, not at runtime. The wpctl/pavucontrol binaries are pinned in
        verify_system_binaries (see test_system_binaries_are_compositors)."""
        data = _vars()
        assert [str(u) for u in data["verify_audio_user_units"]] == [
            "pipewire.socket",
            "pipewire-pulse.socket",
            "wireplumber.service",
        ]

    def test_gui_tools_no_longer_owns_an_always_on_instance_list(self) -> None:
        """The always-on subset moved to the installer/app list; a gui_tools
        instance list would be a second owner and could disagree with the
        processes ags_apps_units starts."""
        variables = _sibling_vars("gui_tools")
        assert "gui_tools_ags_instances" not in variables
        assert "gui_tools_ags_always_on_instances" not in variables

    def test_ags_gate_is_session_aware(self) -> None:
        """The bar and overlay are Hyprland-session apps (autostart.lua); a
        machine provisioned from another session has no Hyprland IPC yet, so
        the gate must pass vacuously there instead of failing the provision."""
        tasks = _load_tasks()
        check = next(
            t for t in tasks if "Hyprland IPC is reachable" in str(t.get("name", ""))
        )
        assert "hyprctl" in str(check), "the IPC check must run hyprctl"
        assert_tasks = [
            t
            for t in _assert_tasks()
            if "difference(verify_ags_list" in str(_module(t).get("that", ""))
        ]
        assert len(assert_tasks) == 1, "expected exactly one always-on AGS assert"
        that = str(_module(assert_tasks[0]).get("that", ""))
        assert "verify_hyprland_check.rc != 0 or" in that, (
            "the always-on assert must pass vacuously without Hyprland IPC"
        )
        warn = next(
            t for t in tasks if "without Hyprland" in str(t.get("name", ""))
        )
        assert "systemd --user units" in str(warn.get("msg", warn)), (
            "the skip must name the units that own the always-on apps"
        )

    def test_system_binaries_are_compositors(self) -> None:
        data = _vars()
        assert [str(b) for b in data["verify_system_binaries"]] == [
            "hyprland",
            "hyprpaper",
            "ags",
            "power-options-gtk",
            "wpctl",
            "pavucontrol",
            "playerctl",
            "grim",
            "slurp",
            "wl-copy",
            "wl-paste",
            "hyprlock",
            "hypridle",
            # Editor: LazyVim plugin installation happens on first launch, so
            # the binary must be installed by the packages role.
            "nvim",
            # AI development tools (provision-ai-ides-and-clis): the AUR
            # binaries for the three IDEs and the two CLIs.
            "antigravity-ide",
            "code",
            "devin-desktop",
            "copilot",
            "codex",
            # REQ-046: Evolution + the gnome-keyring daemon are packages-role
            # PATH binaries; the secret-service D-Bus file is gated below.
            "evolution",
            "gnome-keyring-daemon",
        ]

    def test_secret_service_dbus_activation_file_is_gated(self) -> None:
        """REQ-046: gnome-keyring ships the D-Bus activation file libsecret
        uses for org.freedesktop.secrets. verify stats it read-only and fails
        with a packages-role pointer, so a host without the provider cannot
        pass with "The name is not activatable" waiting at first OAuth use."""
        data = _vars()
        path = str(data["verify_secret_service_dbus_file"])
        assert path == "/usr/share/dbus-1/services/org.freedesktop.secrets.service"

        stats = [
            task
            for task in _stat_tasks()
            if "verify_secret_service_dbus_file_stat" == str(task.get("register"))
        ]
        assert len(stats) == 1, "expected exactly one secret-service stat probe"
        assert "verify_secret_service_dbus_file" in str(_module(stats[0]).get("path"))
        assert stats[0].get("when") == "not ansible_check_mode"

        asserts = [
            task
            for task in _assert_tasks()
            if "verify_secret_service_dbus_file_stat" in str(_module(task).get("that", ""))
        ]
        assert len(asserts) == 1, "expected exactly one secret-service assert"
        that = str(_module(asserts[0]).get("that", ""))
        assert "stat.exists" in that
        assert "stat.isreg" in that
        fail_msg = str(_module(asserts[0]).get("fail_msg", ""))
        assert "org.freedesktop.secrets" in fail_msg
        assert "packages role" in fail_msg or "packages-role" in fail_msg
        assert asserts[0].get("when") == "not ansible_check_mode"

    def test_icons_samples_include_the_settings_panel_glyphs(self) -> None:
        """The icons gate asserts one known render per family in the v1.5.0
        corpus: the bar/panel pairs (battery, volume, microphone), the
        settings family split (wifi-radio, bluetooth-signal, hyprmod), the
        network family split (wifi bare/badge, ethernet, wifi-status), the
        bluetooth bar rune/badge pair and the media panel's filled transport
        glyphs. The hardcoded copy here must track the role's var exactly or
        verify's real requirement drifts out of the structural gate."""
        data = _vars()
        samples = [str(s) for s in data["verify_icons_samples"]]
        assert samples == [
            "{{ verify_state_current_dir }}/icons/battery-0@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/battery-100@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/volume-low@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/volume-low@dark-glass.svg",
            "{{ verify_state_current_dir }}/icons/microphone-mic-on@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/settings-panel-wifi.svg",
            "{{ verify_state_current_dir }}/icons/settings-panel-bluetooth-signal-good.svg",
            "{{ verify_state_current_dir }}/icons/settings-panel-hyprmod.svg",
            "{{ verify_state_current_dir }}/icons/wifi-high-default@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/settings-panel-wifi-signal-full@dark-glass.svg",
            "{{ verify_state_current_dir }}/icons/ethernet-connected-default.svg",
            "{{ verify_state_current_dir }}/icons/wifi-no-internet-default.svg",
            "{{ verify_state_current_dir }}/icons/bluetooth-on@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/bluetooth-off@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/bluetooth-on@dark-glass.svg",
            "{{ verify_state_current_dir }}/icons/settings-panel-bluetooth-signal-full.svg",
            "{{ verify_state_current_dir }}/icons/media-transport-panel-play@wallpaper.svg",
            "{{ verify_state_current_dir }}/icons/media-transport-panel-pause@wallpaper.svg",
        ]

    def test_verify_lists_include_the_phase5_event_modules(self) -> None:
        """Phase 5 event seam: verify gates the AGS bar event-bus modules
        (compositor_configs) and the ICME event-publisher seam (the unit's
        lib/icme-saved.ts + vendored contract) so a real install cannot ship a
        shell or editor whose event seam was never deployed."""
        data = _vars()
        # The bar's event seam (event-bus adapter + event-client port) moved into
        # the EXTERNAL ags-platform unit (AD-17): asserted through the platform
        # unit files, and NO per-file skeleton mirror remains.
        unit = [str(f) for f in data["verify_ags_platform_unit_files"]]
        assert "{{ verify_ags_platform_unit_dir }}/adapters/event-bus.ts" in unit
        assert "{{ verify_ags_platform_unit_dir }}/ports/event-client.ts" in unit
        # REQ-157: bar v0.8.0 and the four app releases import the consumer
        # manifest reader, which first ships in ags-platform v1.9.0. Gate the
        # port file so a v1.8.2 unit cannot pass verify while the import fails.
        assert "{{ verify_ags_platform_unit_dir }}/ports/consumer-manifest.ts" in unit
        # REQ-161: bar v0.9.1 and the four app releases import the consumer
        # runtime, which first ships in ags-platform v1.9.1.
        assert "{{ verify_ags_platform_unit_dir }}/adapters/consumer-runtime.ts" in unit
        skeletons = [str(f) for f in data["verify_compositor_skeleton_files"]]
        assert not any("/platform/" in f for f in skeletons), (
            "the platform is external (AD-17); verify must not mirror it per file"
        )
        # ICME is an immutable standalone tag now: _verify_standalone.yml
        # asserts its installed unit, so no per-file mirror may remain here.
        gui = [str(f) for f in data["verify_gui_tools_app_files"]]
        assert not gui, "gui_tools places no AGS app file anymore"

    def test_verify_compositor_skeletons_have_no_ags_sources(self) -> None:
        """Every AGS app is an immutable standalone tag now, so verify must
        carry NO per-file `config/ags*` skeleton. A stale entry would assert a
        file the role never places (or would resolve INTO an app tag through a
        live link and pin the wrong shape). _verify_standalone.yml asserts the
        installed units instead."""
        data = _vars()
        skeletons = [str(f) for f in data["verify_compositor_skeleton_files"]]
        assert not any("/config/ags" in entry for entry in skeletons), skeletons

    def test_verify_has_no_generated_ags_icon_skeletons(self) -> None:
        """icons.json has ONE producer — the pinned platform artifact app tags
        carry. The compositor role no longer generates a second manifest, so no
        generated-AGS-icon skeleton may remain."""
        data = _vars()
        skeletons = [str(f) for f in data["verify_compositor_skeleton_files"]]
        assert not any(entry.endswith("/icons.json") for entry in skeletons)

    def test_verify_standalone_splits_autostart_by_launch_policy(self) -> None:
        text = (_ROLES_DIR / "tasks" / "_verify_standalone.yml").read_text()
        assert "app.autostart" in text
        assert "--expect-instance " in text
        assert "ags-run-locked" in text
        assert "app.launch == 'always'" in text
        assert "| length - 1) == 0" in text, (
            "an always-on app must not be launched by autostart"
        )
        assert "app.launch == 'on-demand'" in text
        assert "| length - 1) == 1" in text, (
            "the on-demand autostart identity must appear exactly once "
            "(no duplicate process)"
        )

    def test_verify_derives_the_always_on_apps_from_the_same_list(self) -> None:
        tasks = _load_tasks()
        derive = [
            task
            for task in tasks
            if "verify_ags_always_on_apps" in str(task.get("ansible.builtin.set_fact", ""))
        ]
        assert derive, "verify must derive verify_ags_always_on_apps"
        fact = str(derive[0]["ansible.builtin.set_fact"]["verify_ags_always_on_apps"])
        assert "launch', 'equalto', 'always'" in fact
        assert _vars()["verify_ags_always_on_apps"] == []

    def test_verify_checks_the_static_unit_contract(self) -> None:
        text = (_ROLES_DIR / "tasks" / "_verify_units.yml").read_text()
        assert "ExecStop=" in text
        assert "quit -i " in text
        assert "--expect-instance " in text
        assert "/usr/bin/ags run -d " in text
        assert "WantedBy=default.target" in text
        assert "Restart=on-failure" in text
        assert "verify_ags_unit_wants_link" in text
        assert "default.target.wants" in _vars()["verify_ags_units_wants_dir"]
        # Live unit/PID/bus/orphan state belongs to the runtime doctor (RFC
        # §4.3): this file must not run systemctl or read live PIDs.
        assert "systemctl" not in text
        main = (_ROLES_DIR / "tasks" / "main.yml").read_text()
        assert "_verify_units.yml" in main

    def test_unit_vars_derive_from_home_and_the_fixed_ags_bin(self) -> None:
        data = _vars()
        assert data["verify_ags_units_ags_bin"] == "/usr/bin/ags"
        assert data["verify_ags_units_prefix"] == "dotfiles-ags"
        assert "ansible_facts.env.HOME" in str(data["verify_ags_units_dir"])
        assert str(data["verify_ags_units_wants_dir"]).endswith("default.target.wants")

    def test_vars_use_non_deprecated_env_fact(self) -> None:
        """F4 lock: vars read ansible_facts.env, never the deprecated top-level
        ansible_env fact (INJECT_FACTS_AS_VARS injection that hard-breaks on
        ansible-core >= 2.24)."""
        text = str(_vars())
        assert "ansible_facts.env." in text
        assert "{{ ansible_env." not in text

    def test_no_absolute_paths_hardcoded(self) -> None:
        """Trim lock on vars: every path derives from install_dir /
        verify_xdg_config_home / ansible_facts.env — no literal absolute path
        is baked into vars/main.yml."""
        seam_vars = (
            "verify_xdg_config_home",
            "verify_xdg_state_home",
            "verify_state_current_dir",
            "verify_state_appearance_dir",
            "verify_xdg_cache_home",
            "verify_xdg_dirs",
            "verify_install_spine_dirs",
            "verify_install_spine_files",
            "verify_skins_dir",
            "verify_skins_manifests_dir",
            "verify_skins_templates_dir",
            "verify_skins_contracts_dir",
            "verify_skins_schema_file",
            "verify_skins_manifest_paths",
            "verify_skins_template_paths",
            "verify_skins_contract_paths",
            "verify_skins_consumer_pointer_names",
            "verify_assets_dir",
            "verify_assets_tag_dir",
            "verify_assets_pinned_file",
            "verify_settings_files",
            "verify_settings_spine_keys",
            "verify_itr_list_target",
            "verify_config_copy_content",
            "verify_managed_link_dirs",
            "verify_gtk_skeleton_files",
            "verify_btop_spine_dir",
            "verify_btop_config_path",
            "verify_btop_themes_dir",
            "verify_btop_theme_files",
            "verify_btop_theme_paths",
            "verify_cli_bin_dir",
            "verify_cli_tools_checkout_root",
            "verify_tpr_version",
            "verify_tpr_checkout",
            "verify_tpr_image_references",
            "verify_itr_checkout",
            "verify_itr_pin_file",
            "verify_bin_scripts",
            "verify_ags_platform_unit_dir",
            "verify_ags_platform_pin_file",
            "verify_ags_platform_shortcut",
            "verify_ags_apps_unit_dir",
            "verify_ags_apps_bar_dir",
            "verify_ags_apps_pin_file",
            "verify_ags_apps_live_bar_link",
            "verify_ags_apps_resolution_shortcut",
            "verify_ags_apps_unit_files",
            "verify_ags_apps_hypr_pano_dir",
            "verify_ags_apps_live_pano_link",
            "verify_ags_apps_hypr_pano_files",
            "verify_ags_apps_notifications_dir",
            "verify_ags_apps_live_notifications_link",
            "verify_ags_apps_notifications_files",
            "verify_ags_apps_capture_tool_dir",
            "verify_ags_apps_live_capture_link",
            "verify_ags_apps_capture_tool_files",
            "verify_ags_apps_wallpaper_selector_dir",
            "verify_ags_apps_live_wallpaper_selector_link",
            "verify_ags_apps_wallpaper_selector_files",
            "verify_ags_apps_icme_dir",
            "verify_ags_apps_live_icme_link",
            "verify_ags_apps_icme_files",
            "verify_ags_apps_btop_studio_dir",
            "verify_ags_apps_live_btop_studio_link",
            "verify_ags_apps_btop_studio_files",
            "verify_ags_apps_units_apps_file",
            "verify_ags_apps_units_tuple_file",
            "verify_ags_apps_units_install_root",
            "verify_ags_apps_units_platform_shortcut",
            "verify_ags_apps_units_spine_config_dir",
            "verify_ags_apps_units_run_locked",
            "verify_ags_apps_units_autostart_file",
            "verify_ags_apps_units_colors_pointer",
            "verify_ags_apps_units_state_root",
            # Fixed package path, not a user/spine path: AGS ships /usr/bin/ags
            # and the unit's ExecStart/ExecStop must name it (REQ-023).
            "verify_ags_units_ags_bin",
            "verify_ags_units_dir",
            "verify_ags_units_wants_dir",
            "verify_xdg_data_home",
            "verify_desktop_entry_files",
            "verify_assets_desktop_paths",
            # Fixed system paths, not user/spine paths: power-options owns
            # /etc/power-options and its applied marker (REQ-003).
            "verify_power_options_profile_dir",
            "verify_power_options_marker",
            # Fixed system paths, not user/spine paths: SDDM owns
            # /etc/sddm.conf.d and /usr/share/sddm/themes (BUG-004). verify
            # asserts the greeter compositor + the pinned Pixie checkout.
            "verify_sddm_conf",
            "verify_sddm_display_server",
            "verify_sddm_compositor_command",
            "verify_greeter_compositor_packages",
            "verify_pixie_themedir",
            "verify_pixie_main_qml",
            "verify_pixie_repo_ref",
            # Fixed system path: gnome-keyring owns the D-Bus activation file
            # for org.freedesktop.secrets (REQ-046).
            "verify_secret_service_dbus_file",
            "install_dir",
            "manifests_dir",
            "role_path",
            "verify_ags_platform_unit_dir",
            "verify_icon_consumers_dir",
            "verify_icon_consumers_apps_file",
            "verify_icon_consumers_list_file",
            "verify_icon_corpus_file",
            "verify_icon_rules_script",
            "ansible_facts.env",
        )
        hit = _hardcoded_absolute_path(str(_vars()), seam_vars)
        assert hit is None, f"vars/main.yml hardcodes an absolute path: {hit!r} (trim lock)"


class TestVerifyGloviewActivation:
    """REQ-047: GloView activation is a systemd --user oneshot, not autostart.

    This is the deferred verify leg: the unit and its installed scripts must be
    gated on the provisioned host, with the ordering that lets a failure
    notification reach the session's notification daemon.
    """

    def test_vars_name_the_unit_wants_link_and_scripts(self) -> None:
        data = _vars()
        assert data["verify_gloview_unit_name"] == "dotfiles-gloview.service"
        assert "verify_ags_units_dir" in str(data["verify_gloview_unit_file"])
        assert "graphical-session.target.wants" in str(data["verify_gloview_wants_dir"])
        assert str(data["verify_gloview_wants_link"]).endswith(
            "/{{ verify_gloview_unit_name }}"
        )
        assert "verify_cli_bin_dir" in str(data["verify_gloview_activator"])
        assert "verify_cli_bin_dir" in str(data["verify_gloview_rebuild_helper"])

    def test_verify_checks_the_installed_unit_ordering_and_helper(self) -> None:
        tasks = _load_tasks()
        stat = next(
            task
            for task in tasks
            if task.get("name") == "Check the GloView unit, its enabled link and the installed scripts"
        )
        assert stat["ansible.builtin.stat"]["follow"] is False
        loop = [str(item) for item in stat["loop"]]
        assert "verify_gloview_unit_file" in " ".join(loop)
        assert "verify_gloview_wants_link" in " ".join(loop)
        assert "verify_gloview_activator" in " ".join(loop)
        assert "verify_gloview_rebuild_helper" in " ".join(loop)

        assert any(
            task.get("name") == "Resolve the GloView unit enabled link target"
            and task["ansible.builtin.stat"]["follow"] is True
            for task in tasks
        )
        assert any(
            task.get("name") == "Read the installed GloView activation unit"
            and task["ansible.builtin.slurp"]["src"] == "{{ verify_gloview_unit_file }}"
            for task in tasks
        )

        assert_task = next(
            task
            for task in tasks
            if task.get("name") == "Assert the GloView unit, ordering, activator and rebuild helper"
        )
        text = str(assert_task)
        for expected in (
            "Type=oneshot",
            "RemainAfterExit=yes",
            "After=dbus.socket graphical-session.target dotfiles-ags-notifications.service",
            "WantedBy=graphical-session.target",
            "stat.executable",
        ):
            assert expected in text, f"missing verify assertion: {expected!r}"

        # The unit quotes the activator path; verify must compare the quoted
        # form, otherwise a full apply fails on a correct unit (v0.1.85 bug).
        assertions = assert_task["ansible.builtin.assert"]["that"]
        assert any(
            "ExecStart=" in str(clause)
            and '"' in str(clause)
            and "verify_gloview_activator" in str(clause)
            for clause in assertions
        ), "verify must assert the quoted ExecStart form"

        # The template comment names gloview-rebuild; only an ExecStart that
        # runs it is illegal (v0.1.86 apply bug).
        assert any(
            "ExecStart=.*gloview-rebuild" in str(clause)
            for clause in assertions
        ), "verify must reject gloview-rebuild as an ExecStart command"

    def test_unit_and_helper_assertions_are_check_gated(self) -> None:
        assert_task = next(
            task
            for task in _load_tasks()
            if task.get("name") == "Assert the GloView unit, ordering, activator and rebuild helper"
        )
        when = assert_task.get("when")
        clauses = when if isinstance(when, list) else [when]
        assert "not ansible_check_mode" in clauses


class TestVerifyProducerConfig:
    """BUG-007/BUG-008: verify reads the runtime-owned producer config and
    proves the SELECTED producer can generate; image presence alone is not
    enough."""

    def test_producer_config_vars_mirror_the_selected_inputs(self) -> None:
        data = _vars()
        assert str(data["verify_producer_config_path"]) == (
            "{{ install_dir | trim }}/config/dotfiles-runtime/producer.json"
        )
        assert str(data["verify_expected_producer"]) == (
            "{{ runtime_palette_producer | default('tpr', true) }}"
        )
        assert str(data["verify_expected_tpr_engine"]) == (
            "{{ runtime_palette_tpr_engine | default('native', true) }}"
        )
        assert str(data["verify_expected_tpr_runtime"]) == "container"
        assert data["verify_producer_config_schema_version"] == 1

    def test_verify_reads_and_asserts_the_producer_config(self) -> None:
        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]
        read_name = "Read the runtime producer config"
        assert_name = "Assert the runtime producer config matches the selected values"
        assert read_name in names and assert_name in names
        read = tasks[names.index(read_name)]
        assert _module_key(read) == "ansible.builtin.slurp"
        assert _module(read).get("src") == "{{ verify_producer_config_path }}"
        check = tasks[names.index(assert_name)]
        that = " ".join(str(item) for item in _module(check).get("that", []))
        for expected in (
            "verify_producer_config_schema_version",
            "verify_expected_producer",
            "verify_expected_tpr_engine",
            "verify_expected_tpr_runtime",
        ):
            assert expected in that, f"producer config assert must check {expected}"

    def test_selected_tpr_engine_has_an_image_and_a_real_generate_smoke(self) -> None:
        data = _vars()
        assert str(data["verify_tpr_selected_image_reference"]) == (
            "{{ verify_tpr_image_prefix }}-{{ verify_expected_tpr_engine }}-"
            "{{ container_runtime_engine }}:{{ verify_tpr_version }}"
        )
        assert [str(a) for a in data["verify_tpr_smoke_artifacts"]] == [
            "colors.yaml",
            "colors.conf",
            "colors.gtk.css",
            "colors.adw.css",
            "colors.sequences",
            "colors.rasi",
            "colors.kitty",
            "colors.btop.theme",
        ]
        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]
        image_name = "Check the selected tpr engine image exists at the pinned reference"
        smoke_name = "Generate a palette with the selected tpr producer (bounded, temp output)"
        assert image_name in names and smoke_name in names
        image = tasks[names.index(image_name)]
        assert _module(image)["argv"][-1] == "{{ verify_tpr_selected_image_reference }}"
        smoke = tasks[names.index(smoke_name)]
        argv = [str(part) for part in _module(smoke)["argv"]]
        assert argv[0] == "timeout"
        assert "--runtime" in argv and "container" in argv
        assert "--engine" in argv and "{{ verify_expected_tpr_engine }}" in argv
        assert "{{ verify_tpr_smoke_dir.path }}" in argv, (
            "the smoke must write into a temp dir, never live state"
        )
        for name in ("image_name", "smoke_name"):
            task = tasks[names.index(locals()[name])]
            when = task.get("when")
            clauses = when if isinstance(when, list) else [when]
            assert 'verify_expected_producer == "tpr"' in clauses, (
                "tpr-only smoke must gate on the selected producer"
            )


class TestVerifyAgsPinMirror:
    """The legacy monorepo pin is retired; the platform tuple remains shared."""

    def test_legacy_apps_pin_vars_are_retired(self) -> None:
        data = _vars()
        assert not (_ANSIBLE_DIR / "roles" / "ags_apps").exists()
        for retired in (
            "verify_ags_apps_version",
            "verify_ags_apps_platform_version",
            "verify_ags_apps_unit_dir",
            "verify_ags_apps_live_bar_link",
        ):
            assert retired not in data, retired

    def test_verify_platform_pin_mirrors_the_platform_role(self) -> None:
        verify_vars = _vars()
        platform_vars = _sibling_vars("ags_platform")
        assert verify_vars["verify_ags_platform_version"] == platform_vars["ags_platform_version"]
        assert platform_vars["ags_platform_version"] == "v1.9.2"


class TestVerifyRuntimePinMirror:
    """REQ-009: the runtime pin is one version across role, verify and fixture.

    v0.4.1 adds the runtime-owned producer config reader and the tpr container
    runtime. The installer pin, its hand-maintained verify mirror and the fixture
    manifest are separate literals, so this guard fails while any leg still says
    v0.4.0. `verify_runtime_tool_version` is the tag without its leading `v` —
    the runtime's `version` subcommand prints package metadata, not the tag.
    """

    def test_engine_consumes_runtime_v0_4_1(self) -> None:
        verify_vars = _vars()
        manifest = yaml.safe_load(
            (
                composition_root()
                / "dotfiles"
                / "provisioning"
                / "cli-tools.yaml"
            ).read_text()
        )
        runtime = next(
            entry
            for entry in manifest["entries"]
            if entry["name"] == "dotfiles-runtime"
        )
        assert runtime["tag"] == "v0.4.1", (
            "the cli-tools manifest must pin dotfiles-runtime v0.4.1 "
            f"(producer config + tpr container runtime); got {runtime['tag']!r}"
        )
        assert verify_vars["verify_runtime_version"] == (
            "{{ cli_tools_tags['dotfiles-runtime'] }}"
        ), (
            "verify_runtime_version must derive from the cli_tools_tags fact "
            f"(manifest pin {runtime['tag']}); got "
            f"{verify_vars['verify_runtime_version']!r}"
        )
        assert render_pin(verify_vars["verify_runtime_version"]) == "v0.4.1", (
            "the derived runtime pin must resolve to the manifest pin v0.4.1; got "
            f"{render_pin(verify_vars['verify_runtime_version'])!r}"
        )
        assert render_pin(verify_vars["verify_runtime_tool_version"]) == "0.4.1", (
            "verify_runtime_tool_version must render the tag without its leading "
            f"'v' (0.4.1); got {verify_vars['verify_runtime_tool_version']!r}"
        )

    def test_tool_version_is_the_tag_without_its_prefix(self) -> None:
        verify_vars = _vars()
        assert render_pin(verify_vars["verify_runtime_tool_version"]) == render_pin(
            verify_vars["verify_runtime_version"]
        ).removeprefix("v")


class TestVerifyAssetsSchemaWindow:
    """S5 (AD-12): the deployed pin and contracts are re-asserted, not assumed."""

    def test_assets_schema_support_mirrors_the_assets_role(self) -> None:
        """One window, two readers: the fetch and verify cannot disagree."""
        verify_support = _vars().get("verify_assets_schema_support")
        assets_vars = _sibling_vars("assets")
        assert verify_support == assets_vars["assets_schema_support"], (
            "verify_assets_schema_support must equal the assets role's "
            "assets_schema_support (deploy-coverage locks this too)"
        )
        schema_bearing = {
            name
            for name, entry in assets_vars["assets_classes"].items()
            if entry.get("schema") is not None
        }
        assert set(verify_support) == schema_bearing
        assert "configs" not in verify_support and "content" not in verify_support, (
            "configs/content ship no schema contract, so they have no window entry"
        )
        assert all(isinstance(value, int) and value >= 1 for value in verify_support.values())

    def test_assets_pin_content_is_asserted_not_just_presence(self) -> None:
        """A present `pinned` file proves nothing: its CONTENT is the pin.

        A stale tag beside a new <tag>/ dir is the exact half state a manual
        bump leaves, and presence-only checks pass it.
        """
        tasks = _load_tasks()
        names = [str(task.get("name")) for task in tasks]
        read = tasks[names.index("Read the deployed assets pin file")]
        assert _module_key(read) == "ansible.builtin.slurp"
        assert _module(read).get("src") == "{{ verify_assets_pinned_file }}"
        assert read.get("when") == "not ansible_check_mode"
        assertion = tasks[names.index("Assert the deployed assets pin equals the manifest tag")]
        that = str(_module(assertion).get("that"))
        assert "verify_assets_pin_raw.content" in that
        assert "verify_assets_pinned_tag" in that
        fail_msg = str(_module(assertion).get("fail_msg"))
        assert "verify_assets_pinned_file" in fail_msg
        assert assertion.get("when") == "not ansible_check_mode"

    def test_deployed_assets_schema_contracts_are_read_from_the_tag_dir(self) -> None:
        """verify re-reads the DEPLOYED contracts, not the repo or the manifest."""
        tasks = _selected_verify_assets_tasks()
        find = next(
            task
            for task in tasks
            if task.get("name") == "Find the deployed template schema contracts"
        )
        module = _module(find)
        assert module.get("paths") == "{{ verify_assets_tag_dir }}/templates"
        assert module.get("patterns") == "*.vars.schema.json"
        assert module.get("hidden") is True, "the zsh contract is hidden"
        slurps = [task for task in tasks if _module_key(task) == "ansible.builtin.slurp"]
        assert len(slurps) == 5, (
            "the pin file + icons + desktop + skins + the template loop are slurped"
        )
        for task in slurps:
            src = str(_module(task).get("src"))
            if src == "{{ item.path }}":
                assert "verify_assets_template_schema_files" in str(task.get("loop")), (
                    f"{task.get('name')!r} loops an unexpected source"
                )
                continue
            assert src == "{{ verify_assets_pinned_file }}" or src.startswith(
                "{{ verify_assets_tag_dir }}/"
            ), f"{task.get('name')!r} reads {src!r}, not the deployed tag dir"
        for task in tasks:
            assert task.get("when") == "not ansible_check_mode", (
                f"{task.get('name')!r} must declare its check gate"
            )
        for name in (
            "Assert the deployed icons schema_major is in the consumer support window",
            "Assert the deployed desktop schema_major is in the consumer support window",
            "Assert the deployed skins schema_major is in the consumer support window",
            "Assert every deployed template schema_major is in the consumer support window",
        ):
            assertion = tasks[[str(t.get("name")) for t in tasks].index(name)]
            module = _module(assertion)
            assert "verify_assets_schema_support" in str(module.get("that")), name
            assert "schema_major" in str(module.get("that")), name
            fail_msg = str(module.get("fail_msg"))
            assert "verify_assets_schema_support" in fail_msg, (
                f"{name!r} must name the accepted window"
            )

    def test_deployed_assets_contracts_pass_in_window(self, tmp_path: Path) -> None:
        """Positive control: an in-window deployed corpus passes read-only."""
        spine = tmp_path / "spine"
        pin = str(_vars()["verify_assets_pinned_tag"])
        _write_deployed_assets(spine, pin, {"icons": 2, "templates": 1, "desktop": 1, "skins": 2})
        result = _run_verify_assets_tasks(
            tmp_path, _selected_verify_assets_tasks(), _verify_assets_extra_vars(spine)
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert "changed=0" in output
        assert "failed=0" in output

    def test_verify_rejects_a_wrong_assets_pin(self, tmp_path: Path) -> None:
        """S5 negative: `pinned` recording another tag must fail verify."""
        spine = tmp_path / "spine"
        pin = str(_vars()["verify_assets_pinned_tag"])
        _write_deployed_assets(spine, "v0.4.0", {"icons": 2, "templates": 1, "desktop": 1, "skins": 2})
        result = _run_verify_assets_tasks(
            tmp_path, _selected_verify_assets_tasks(), _verify_assets_extra_vars(spine)
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a stale pinned tag must fail verify"
        assert str(spine / "assets" / "pinned") in output, output
        assert "records 'v0.4.0'" in output, output
        assert f"pin is {pin}" in output, output

    def test_verify_rejects_an_out_of_window_assets_schema(self, tmp_path: Path) -> None:
        """S5 negative: a deployed contract ahead of the window must fail."""
        spine = tmp_path / "spine"
        pin = str(_vars()["verify_assets_pinned_tag"])
        _write_deployed_assets(spine, pin, {"icons": 3, "templates": 1, "desktop": 1, "skins": 2})
        result = _run_verify_assets_tasks(
            tmp_path, _selected_verify_assets_tasks(), _verify_assets_extra_vars(spine)
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0
        assert "icons/schema.json" in output, output
        assert "declares schema_major 3" in output
        assert "supports icons schema_major 2" in output

    def test_verify_assets_schema_check_is_check_mode_safe(self, tmp_path: Path) -> None:
        """A dry run against an absent spine stays dry and green."""
        spine = tmp_path / "not-provisioned"
        tasks = _selected_verify_assets_tasks()
        result = _run_verify_assets_tasks(
            tmp_path, tasks, _verify_assets_extra_vars(spine), check=True
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert f"skipped={len(tasks)}" in output, output


_SKIN_VERIFY_TASK_NAMES = (
    # The derivation input: the ONE composition app list (apps.yaml) becomes
    # `verify_ags_apps_document`, which the CSS target set is derived from.
    "Read the composition app list and program tuple for the AGS owner audit",
    "Check the deployed skin plane data is present",
    "Assert the deployed skin plane data has the pinned types",
    "Assert the deployed skin class declares its non-app CSS targets",
    "Find the deployed skin CSS target templates",
    "Derive the deployed skin target names from the template files",
    "Assert the deployed skin target set is exactly the derived set",
    "Read the deployed skin manifests",
    "Validate the deployed skin manifests against the v2 token paths",
    "Assert the deployed skin manifests have the pinned v2 shape",
    "Read the deployed skin templates",
    "Assert every deployed skin template carries resolvable v2 token placeholders",
    "Expand every deployed skin template for every manifest and mode",
    "Assert every deployed skin template expands for every manifest and mode",
    "Read the deployed skins v2 schema envelope",
    "Read the vendored appearance-json contract",
    "Assert the deployed skins schema envelope is the v2 appearance envelope",
    "Assert the vendored appearance-json contract requires the v2 resolved shape",
    "Stat the deployed vendored skin contracts with sha256 checksums",
    "Read the deployed skin contracts PIN",
    "Assert the deployed skin contracts PIN names the expected tag",
    "Assert every deployed vendored skin contract matches its PIN sha256",
)


def _selected_verify_skin_tasks() -> list[dict[str, object]]:
    by_name = {str(task.get("name")): task for task in _load_tasks()}
    missing = [name for name in _SKIN_VERIFY_TASK_NAMES if name not in by_name]
    assert not missing, f"role is missing the REQ-020 skin tasks {missing}"
    return [by_name[name] for name in _SKIN_VERIFY_TASK_NAMES]


def _run_verify_skin_tasks(
    tmp_path: Path,
    tasks: list[dict[str, object]],
    install: Path,
    *,
    manifests_dir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the real skin-plane tasks with the role vars against a temp spine."""
    ansible_playbook = shutil.which("ansible-playbook")
    if ansible_playbook is None:
        pytest.skip("ansible-playbook not installed; skipping task execution")
    playbook = tmp_path / "play-skins.yml"
    playbook.write_text(
        yaml.safe_dump(
            [
                {
                    "name": "REQ-020 skin verify probe",
                    "hosts": "localhost",
                    "gather_facts": False,
                    "vars_files": [str(_ROLES_DIR / "vars" / "main.yml")],
                    "vars": {
                        "install_dir": str(install),
                        "manifests_dir": str(
                            manifests_dir
                            or composition_root() / "dotfiles" / "provisioning"
                        ),
                    },
                    "tasks": tasks,
                }
            ],
            sort_keys=False,
        )
    )
    env = dict(os.environ)
    env["ANSIBLE_CONFIG"] = str(_ANSIBLE_DIR / "ansible.cfg")
    return subprocess.run(
        [ansible_playbook, "-i", "localhost,", "-c", "local", str(playbook)],
        capture_output=True,
        text=True,
        env=env,
    )


class TestVerifyAssetOutcomeTasks:
    """BUG-013: the asset-outcome gate derives icon group dirs from the corpus."""

    def test_asset_dirs_do_not_hand_list_icon_groups(self) -> None:
        dirs = [str(item) for item in _vars()["verify_asset_dirs"]]
        assert "icon-templates" in dirs
        assert not any(path.startswith("icon-templates/") for path in dirs), (
            "icon group dirs must be DERIVED from the deployed corpus, not "
            f"hand-listed (BUG-013); got {dirs}"
        )
        assert "icon-templates/media-transport-panel" not in dirs
        assert "icon-templates/capture-tool" not in dirs

    def test_type_assert_is_loop_based_and_defaults_missing_stats(self) -> None:
        task = next(
            item
            for item in _load_tasks()
            if item.get("name") == "Assert assets deployed with correct types"
        )
        body = yaml.safe_dump(task)
        assert "selectattr('stat.isdir')" not in body
        assert "selectattr('stat.isreg')" not in body
        assert "item.stat.isdir | default(false)" in body
        assert "item.stat.isreg | default(false)" in body
        assert "item.item" in body

    def test_passes_on_a_v15_group_spine(self, tmp_path: Path) -> None:
        install = tmp_path / "install"
        _write_asset_outcome_spine(install)
        result = _run_verify_asset_outcome_tasks(tmp_path, install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "failed=0" in result.stdout

    def test_passes_on_the_full_v15_corpus(self, tmp_path: Path) -> None:
        install = tmp_path / "install"
        corpus = yaml.safe_load(
            (
                Path(__file__).resolve().parents[1]
                / "fixtures"
                / "icon-consumers"
                / "corpus"
                / "icons.yaml"
            ).read_text()
        )
        groups = tuple(str(group) for group in corpus)
        assert len(groups) == 27
        _write_asset_outcome_spine(install, groups=groups)
        result = _run_verify_asset_outcome_tasks(tmp_path, install)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "failed=0" in result.stdout

    def test_missing_group_dir_fails_naming_the_group(self, tmp_path: Path) -> None:
        install = tmp_path / "install"
        _write_asset_outcome_spine(install)
        shutil.rmtree(install / "icon-templates" / "wifi")
        result = _run_verify_asset_outcome_tasks(tmp_path, install)
        assert result.returncode != 0
        output = result.stdout + result.stderr
        assert "icon group wifi" in output
        assert "canonical template directory" in output

    def test_leftover_stale_group_dir_is_not_required(self, tmp_path: Path) -> None:
        """The retired media-transport-panel directory may linger; the corpus
        (media) is the inventory, so verify must not require the stale name."""
        install = tmp_path / "install"
        _write_asset_outcome_spine(install)
        stale = install / "icon-templates" / "media-transport-panel" / "default" / "default"
        stale.mkdir(parents=True)
        (stale / "icon.svg").write_text("<svg/>\n")
        result = _run_verify_asset_outcome_tasks(tmp_path, install)
        assert result.returncode == 0, result.stdout + result.stderr

    def test_missing_non_group_dir_fails_naming_the_path(self, tmp_path: Path) -> None:
        install = tmp_path / "install"
        _write_asset_outcome_spine(install)
        shutil.rmtree(install / "config" / "theme-producer" / "templates")
        result = _run_verify_asset_outcome_tasks(tmp_path, install)
        assert result.returncode != 0
        output = result.stdout + result.stderr
        assert "config/theme-producer/templates" in output
        assert "missing or has the wrong inode type" in output


class TestVerifySkinPlane:
    """REQ-020: the deployed skin data is verified on the host, read-only."""

    def test_deployed_skin_plane_passes_the_shape_and_hash_checks(
        self, tmp_path: Path
    ) -> None:
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert "changed=0" in output
        assert "failed=0" in output

    def test_deployed_skin_plane_accepts_the_fifth_terminal_host_manifest(
        self, tmp_path: Path
    ) -> None:
        """REQ-039/REQ-040: all five manifests expand through the DERIVED CSS
        targets and the rofi rasi artifact."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        manifests = sorted(
            path.name for path in (install / "skins" / "manifests").iterdir()
        )
        assert manifests == [
            "flat.toml",
            "glass.toml",
            "paper.toml",
            "terminal-host.toml",
            "terminal.toml",
        ]
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert "failed=0" in output, output

    def test_skin_plane_rejects_a_tampered_terminal_manifest(
        self, tmp_path: Path
    ) -> None:
        """REQ-026: terminal must stay dense-monospace (radius 0 + monospace)."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        manifest = install / "skins" / "manifests" / "terminal.toml"
        manifest.write_text(
            _skin_manifest_body("terminal").replace(
                'font-family = "JetBrainsMono Nerd Font, monospace"',
                'font-family = "inherit"',
            )
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a non-mono terminal manifest must fail verify"
        assert "terminal type.font-family" in output, output

    def test_skin_plane_rejects_a_retired_capture_layout_block(
        self, tmp_path: Path
    ) -> None:
        """REQ-026: v0.13.0 removed the CSS-min ags-capture/btop layout blocks."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        manifest = install / "skins" / "manifests" / "glass.toml"
        manifest.write_text(
            _skin_manifest_body("glass")
            + "\n[groups.layout.ags-capture]\npanel-width = 560\n"
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a retired capture layout block must fail verify"
        assert "retired CSS-min layout block" in output, output

    def test_skin_plane_rejects_a_missing_per_app_template(
        self, tmp_path: Path
    ) -> None:
        """REQ-021/REQ-033: every apps.yaml configDir target must be deployed.

        The app is still in the app list, so the DERIVED set contains its
        target and the set-equality assert names it missing.
        """
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        (install / "skins" / "templates" / "ags-clipboard.gtk.css.j2").unlink()
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a missing per-app template must fail verify"
        assert "not the derived set" in output, output
        assert "ags-clipboard" in output, output

    def test_skin_plane_rejects_a_schema_without_non_app_targets(
        self, tmp_path: Path
    ) -> None:
        """Version skew: the old schema (frozen.required_targets only) cannot
        feed the derivation, so verify fails naming the required assets tag."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        _rewrite_skin_schema(
            install, lambda data: data["frozen"].pop("non_app_targets", None)
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a schema without non_app_targets must fail"
        assert "frozen.non_app_targets" in output, output
        assert "v1.5.0" in output, output

    def test_skin_plane_rejects_an_extra_target_template(self, tmp_path: Path) -> None:
        """An extra template is not in the derived set, so it must fail."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        (install / "skins" / "templates" / "ags-retired.gtk.css.j2").write_text(
            ".skin { color: {{SKIN_INK_INK}}; }\n"
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "an extra target template must fail verify"
        assert "not the derived set" in output, output
        assert "ags-retired" in output, output

    def test_skin_plane_derives_an_eighth_app_target_with_no_list_edit(
        self, tmp_path: Path
    ) -> None:
        """Proof of the rule: append an eighth app to a fixture apps.yaml and
        deploy its derived template -- verify passes with no target-list edit
        anywhere, and the template is accepted because the set is derived."""
        provisioning = tmp_path / "provisioning"
        shutil.copytree(
            composition_root() / "dotfiles" / "provisioning", provisioning
        )
        apps_file = provisioning / "apps.yaml"
        document = yaml.safe_load(apps_file.read_text())
        document["apps"].append(
            {
                "app": "newness",
                "installDir": "newness",
                "owner": "standalone",
                "repo": "https://example.invalid/ags-newness.git",
                "tag": "v0.1.0",
                "instance": "newness",
                "configDir": "ags-newness",
                "configLink": "ags-newness",
                "spineLink": "ags-newness",
                "xdgLink": "ags-newness",
                "launch": "on-demand",
                "cutoverId": "REQ-154",
            }
        )
        apps_file.write_text(yaml.safe_dump(document, sort_keys=False))
        install = tmp_path / "spine"
        _write_deployed_skins(install, apps_file=apps_file)
        derived = _skin_target_files(apps_file)
        assert "ags-newness.gtk.css.j2" in derived
        result = _run_verify_skin_tasks(
            tmp_path,
            _selected_verify_skin_tasks(),
            install,
            manifests_dir=provisioning,
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert "failed=0" in output, output

    def test_skin_plane_rejects_a_tampered_v2_manifest(
        self, tmp_path: Path
    ) -> None:
        """A v1/partial manifest must fail the v2 shape gate."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        manifest = install / "skins" / "manifests" / "glass.toml"
        manifest.write_text(
            'schemaVersion = 1\nname = "glass"\n[shape]\nradius-panel = 12\n'
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a v1 manifest must fail the v2 plane verify"
        assert "schemaVersion is 1, expected 2" in output, output
        assert "missing the nested groups table" in output, output

    def test_skin_plane_rejects_a_tampered_template(self, tmp_path: Path) -> None:
        """A template placeholder outside the v2 paths must fail verify."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        template = install / "skins" / "templates" / "ags-capture.gtk.css.j2"
        template.write_text(".capture { color: {{SKIN_NOT_A_TOKEN}}; }\n")
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "an unknown placeholder must fail verify"
        assert "placeholder" in output, output

    def test_skin_plane_accepts_the_assets_v0180_v0110_envelope(
        self, tmp_path: Path
    ) -> None:
        """REQ-041: the deployed skins schema names the accepted contracts
        tag v0.14.0 and vendors the fourth canonical (generation) schema."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        schema = json.loads((install / "skins" / "schema.json").read_text())
        assert schema["canonical"]["tag"] == "v0.14.0"
        assert "skins/contracts/generation-manifest.schema.json" in schema[
            "canonical"
        ]["vendored_paths"]
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, output
        assert "failed=0" in output, output

    @pytest.mark.parametrize("tag", ["v0.7.0", "v0.12.0"])
    def test_skin_plane_rejects_a_stale_contract_tag(
        self, tmp_path: Path, tag: str
    ) -> None:
        """BUG-012: a pre-host-defaults canonical tag (or an assets tag posing
        as one) must fail even though the rest of the envelope is v2."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        _rewrite_skin_schema(
            install, lambda data: data["canonical"].__setitem__("tag", tag)
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, (
            f"canonical tag {tag} must fail the v0.14.0 envelope gate"
        )
        assert "is not the pinned Appearance v2 envelope" in output, output
        assert "v0.14.0" in output, output

    def test_skin_plane_rejects_a_missing_canonical_tag(
        self, tmp_path: Path
    ) -> None:
        """BUG-012: the canonical tag is mandatory, not an optional extra."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        _rewrite_skin_schema(
            install, lambda data: data["canonical"].pop("tag", None)
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, f"a missing canonical tag must fail verify: {output}"

    def test_skin_plane_rejects_a_missing_generation_vendored_path(
        self, tmp_path: Path
    ) -> None:
        """BUG-012: v0.14.0 vendors generation-manifest.schema.json; dropping it
        from the envelope must fail rather than silently pass the delegate set."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        _rewrite_skin_schema(
            install,
            lambda data: data["canonical"]["vendored_paths"].remove(
                "skins/contracts/generation-manifest.schema.json"
            ),
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, (
            "a missing generation vendored path must fail the v0.14.0 envelope"
        )
        assert "is not the pinned Appearance v2 envelope" in output, output

    def test_skin_plane_rejects_a_missing_generation_contract(
        self, tmp_path: Path
    ) -> None:
        """BUG-012: the generation contract is PIN-hashed like every vendored
        schema, so its absence must fail the contract-count/hash checks."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        (install / "skins" / "contracts" / "generation-manifest.schema.json").unlink()
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, (
            f"a missing vendored generation contract must fail verify: {output}"
        )

    def test_skin_plane_rejects_a_tampered_contract(self, tmp_path: Path) -> None:
        """A vendored contract byte change must fail the PIN hash gate."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        contract = install / "skins" / "contracts" / "skin-token.schema.json"
        contract.write_text('{"tampered": true}\n')
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a tampered contract must fail verify"
        assert "does not match its sha256 line" in output, output


    def test_skin_plane_rejects_a_missing_window_role(self, tmp_path: Path) -> None:
        """contracts v0.14.0: surface.window is required, never aliased."""
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        manifest = install / "skins" / "manifests" / "glass.toml"
        text = manifest.read_text()
        start = text.index("[groups.surface.window]")
        end = text.index("[groups.surface.panel]")
        manifest.write_text(text[:start] + text[end:])
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a manifest without window must fail verify"
        assert "groups.surface.window" in output, output

    def test_skin_plane_rejects_an_out_of_range_window_opacity(
        self, tmp_path: Path
    ) -> None:
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        manifest = install / "skins" / "manifests" / "glass.toml"
        manifest.write_text(
            manifest.read_text().replace("opacity = 0.94", "opacity = 1.5")
        )
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "an out-of-range opacity must fail verify"
        assert "surface.window.opacity" in output, output

    def test_skin_plane_rejects_a_missing_kitty_template(
        self, tmp_path: Path
    ) -> None:
        install = tmp_path / "spine"
        _write_deployed_skins(install)
        (install / "skins" / "templates" / "kitty.conf.j2").unlink()
        result = _run_verify_skin_tasks(
            tmp_path, _selected_verify_skin_tasks(), install
        )
        output = result.stdout + result.stderr
        assert result.returncode != 0, "a missing kitty artifact must fail verify"
        assert "incomplete" in output, output


class TestVerifyKittyImportOrder:
    """The rendered static kitty config must import colors, appearance, local."""

    def _task(self) -> dict[str, object]:
        matches = [
            task
            for task in _load_tasks()
            if task.get("name")
            == "Check rendered kitty.conf import order and the generated appearance conf"
        ]
        assert len(matches) == 1
        return matches[0]

    def _run(
        self, kitty: Path, generated: Path
    ) -> subprocess.CompletedProcess[str]:
        argv = [str(part) for part in _module(self._task())["argv"]]
        script = argv[2]
        return subprocess.run(
            [sys.executable, "-c", script, str(kitty), str(generated)],
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_import_order_and_generated_conf_pass(self, tmp_path: Path) -> None:
        kitty = tmp_path / "kitty.conf"
        generated = tmp_path / "state" / "appearance" / "kitty.conf"
        generated.parent.mkdir(parents=True)
        generated.write_text("font_family monospace\n")
        kitty.write_text(
            "# managed by provisioning\n"
            "include /state/dotfiles/current/colors.kitty\n"
            "include appearance.conf\n"
            "include local.conf\n"
            "auto_reload_config -1\n"
        )
        result = self._run(kitty, generated)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "colors -> appearance -> local" in result.stdout

    @pytest.mark.parametrize(
        "body, message",
        [
            (
                "include /state/colors.kitty\ninclude local.conf\n",
                "missing `include appearance.conf`",
            ),
            (
                "include /state/colors.kitty\n"
                "include local.conf\n"
                "include appearance.conf\n",
                "import order is",
            ),
            (
                "include appearance.conf\n"
                "include /state/colors.kitty\n"
                "include local.conf\n",
                "first managed line",
            ),
        ],
    )
    def test_bad_import_order_fails(
        self, tmp_path: Path, body: str, message: str
    ) -> None:
        kitty = tmp_path / "kitty.conf"
        generated = tmp_path / "appearance" / "kitty.conf"
        generated.parent.mkdir(parents=True)
        generated.write_text("font_family monospace\n")
        kitty.write_text(body)
        result = self._run(kitty, generated)
        assert result.returncode != 0
        assert message in result.stderr, result.stderr

    def test_missing_generated_conf_fails(self, tmp_path: Path) -> None:
        kitty = tmp_path / "kitty.conf"
        kitty.write_text(
            "include /state/colors.kitty\n"
            "include appearance.conf\n"
            "include local.conf\n"
        )
        result = self._run(kitty, tmp_path / "missing.conf")
        assert result.returncode != 0
        assert "missing generated appearance/kitty.conf" in result.stderr


class TestVerifyDisplayManagerGreeter:
    """BUG-004: verify must prove the SDDM Wayland greeter can start.

    The 90 s session bounce happened because `DisplayServer=wayland` had no
    compositor: SDDM fell back to `x11-user`, the login got a new VT, and the
    session was torn down. These checks are STATIC — verify never restarts SDDM
    (that would kill the live session); the behavioral gate is the post-reboot
    OPS-0113 five-login check.
    """

    def test_weston_is_the_pinned_greeter_compositor(self) -> None:
        data = _vars()
        role = _sibling_vars("display_manager")
        assert [str(p) for p in data["verify_greeter_compositor_packages"]] == ["weston"]
        role_packages = [str(p) for p in role["display_manager_sddm_packages"]]
        assert "weston" in role_packages, (
            "verify would pass only by accident: the role no longer installs weston"
        )

    def test_sddm_config_expectations_mirror_the_role(self) -> None:
        data = _vars()
        role = _sibling_vars("display_manager")
        assert str(data["verify_sddm_conf"]) == str(role["display_manager_sddm_conf"])
        assert str(data["verify_sddm_display_server"]) == str(
            role["display_manager_sddm_display_server"]
        )
        assert str(data["verify_sddm_compositor_command"]) == str(
            role["display_manager_sddm_compositor_command"]
        )
        assert data["verify_sddm_display_server"] == "wayland", (
            "the greeter must stay Wayland — x11 reintroduces the GPU freeze"
        )
        assert data["verify_sddm_compositor_command"] == "weston --shell=kiosk"

    def test_pixie_pin_mirrors_the_role(self) -> None:
        data = _vars()
        role = _sibling_vars("display_manager")
        assert str(data["verify_pixie_repo_ref"]) == str(
            role["display_manager_pixie_repo_ref"]
        )
        assert str(data["verify_pixie_themedir"]) == str(
            role["display_manager_pixie_themedir"]
        )
        assert str(data["verify_pixie_main_qml"]) == (
            "{{ verify_pixie_themedir }}/Main.qml"
        )
        assert len(str(data["verify_pixie_repo_ref"])) == 40, (
            "the theme pin must be a commit SHA, not a moving branch"
        )

    def test_compositor_config_and_pixie_pin_are_asserted(self) -> None:
        """The tasks exist, are gated for check mode, and assert the exact
        failure modes: missing weston, a non-Wayland config, a drifted Pixie
        checkout, and an unpatched login timeout."""
        tasks = _load_tasks()
        by_name = {str(task.get("name")): task for task in tasks}

        probe = by_name["Check the greeter compositor is on PATH"]
        assert _module_key(probe) == "ansible.builtin.shell"
        assert "command -v {{ item }}" in _module_text(probe)
        assert probe.get("loop") == "{{ verify_greeter_compositor_packages }}"
        assert probe.get("when") == "not ansible_check_mode"
        probe_assert = by_name["Assert the greeter compositor is on PATH"]
        assert "verify_greeter_compositor_checks" in str(
            _module(probe_assert).get("that")
        )
        assert "x11-user" in str(_module(probe_assert).get("fail_msg"))
        assert probe_assert.get("when") == "not ansible_check_mode"

        conf = by_name["Read the rendered SDDM config"]
        assert _module_key(conf) == "ansible.builtin.slurp"
        assert _module(conf).get("src") == "{{ verify_sddm_conf }}"
        assert conf.get("when") == "not ansible_check_mode"
        conf_assert = by_name[
            "Assert the SDDM config keeps the Wayland greeter and names its compositor"
        ]
        that = str(_module(conf_assert).get("that"))
        assert "DisplayServer=" in that
        assert "[Wayland]" in that
        assert "CompositorCommand=" in that
        assert conf_assert.get("when") == "not ansible_check_mode"

        head = by_name["Read the installed Pixie theme HEAD"]
        assert _module_key(head) == "ansible.builtin.command"
        argv = [str(arg) for arg in _module(head)["argv"]]
        assert argv[:2] == ["git", "-c"]
        assert "safe.directory=*" in argv, (
            "the theme checkout is root-owned; git refuses it as the verify user "
            "without safe.directory (observed live: dubious ownership)"
        )
        assert "rev-parse" in argv and "HEAD" in argv
        assert head.get("when") == "not ansible_check_mode"
        head_assert = by_name["Assert the installed Pixie theme is the pinned commit"]
        assert "verify_pixie_repo_ref" in str(_module(head_assert).get("that"))
        assert head_assert.get("when") == "not ansible_check_mode"

        qml = by_name["Read the installed Pixie theme login timeout"]
        assert _module_key(qml) == "ansible.builtin.slurp"
        assert _module(qml).get("src") == "{{ verify_pixie_main_qml }}"
        assert qml.get("when") == "not ansible_check_mode"
        patch_assert = by_name["Assert the Pixie login-timeout patch is applied exactly once"]
        that = str(_module(patch_assert).get("that"))
        assert "interval: 0" in that
        assert "interval: 5000" in that
        assert patch_assert.get("when") == "not ansible_check_mode"


class TestVerifyPlaybook:
    _PATH = _ANSIBLE_DIR / "playbooks" / "verify.yaml"

    def test_parses_with_simple_localhost_structure(self) -> None:
        plays = yaml.safe_load(self._PATH.read_text())
        assert isinstance(plays, list) and len(plays) == 1
        play = plays[0]
        assert play["hosts"] == "localhost"
        assert play["gather_facts"] is True
        assert play["roles"] == ["verify"]
        assert "become" not in play, "verify playbook must not use become"
        assert "become_user" not in play, "verify playbook must not use become_user"

    def test_no_group_by_distro_selection(self) -> None:
        """Distro-agnostic (NFR-3): unlike packages.yaml there is NO group_by
        distro-selection mechanism in the verify playbook."""
        plays = yaml.safe_load(self._PATH.read_text())
        assert isinstance(plays, list) and len(plays) == 1
        play = plays[0]
        assert "group_by" not in play, "verify playbook must not use group_by"
        assert "groups" not in play, "verify playbook must not group hosts"

    def test_syntax_check_exits_zero(self) -> None:
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping syntax-check")
        env = _test_env(ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"))
        result = subprocess.run(
            [
                ansible_playbook,
                "--syntax-check",
                str(self._PATH),
                "-e",
                "install_dir=/tmp/x",
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )
        assert result.returncode == 0, result.stdout + result.stderr


class TestEngineTagAssertion:
    """R-17: verify asserts the engine that provisioned the host.

    The composition's `installer.pin` is the one source; bootstrap passes it as
    `expected_engine_tag`, and verify compares it to the installed
    `dotfiles-provision version`. The empty default keeps a hand-run verify
    against a development checkout usable.
    """

    _READ = "Read the installed engine version"
    _ASSERT = "Assert the installed engine version matches the expected pin"

    def test_expected_engine_tag_is_an_extra_var_with_an_empty_default(self) -> None:
        default = str(_vars()["verify_expected_engine_tag"]).strip()
        assert default == "{{ expected_engine_tag | default('', true) }}", default

    def test_the_role_reads_the_installed_engine_version(self) -> None:
        tasks = _load_tasks()
        names = [str(task.get("name", "")) for task in tasks]
        assert self._READ in names and self._ASSERT in names
        assert names.index(self._READ) < names.index(self._ASSERT), (
            "the version read must precede the assert that consumes it"
        )

        read = tasks[names.index(self._READ)]
        assert _module_key(read) == "ansible.builtin.command"
        argv = _module(read).get("argv")
        assert isinstance(argv, list)
        assert argv[0] == "{{ verify_cli_bin_dir | trim }}/dotfiles-provision"
        assert argv[1:] == ["--output-format", "plain", "version"], argv
        assert read.get("changed_when") is False
        assert read.get("failed_when") is False, (
            "a missing engine binary must reach the assert, which names both "
            "the expected and observed versions"
        )
        assert read.get("tags") == ["engine"]
        when = " ".join(str(clause) for clause in read.get("when", []))
        assert "not ansible_check_mode" in when
        assert "verify_expected_engine_tag" in when

    def test_the_assert_compares_the_normalized_version_to_the_pin(self) -> None:
        tasks = _load_tasks()
        by_name = {str(task.get("name")): task for task in tasks}
        assert_task = by_name[self._ASSERT]
        assert _module_key(assert_task) == "ansible.builtin.assert"
        that = str(_module(assert_task).get("that"))
        assert "verify_engine_version_check.rc == 0" in that
        assert "verify_engine_version_check.stdout | trim" in that
        assert "verify_expected_engine_tag | trim | regex_replace('^v', '')" in that, (
            "the package metadata reports `0.1.1` while installer.pin says "
            "`v0.1.1`; the comparison must normalize the tag prefix"
        )
        fail_msg = str(_module(assert_task).get("fail_msg"))
        assert "installer.pin" in fail_msg
        assert "verify_expected_engine_tag" in fail_msg
        assert "verify_engine_version_check.stdout" in fail_msg
        assert assert_task.get("tags") == ["engine"]
        when = " ".join(str(clause) for clause in assert_task.get("when", []))
        assert "not ansible_check_mode" in when
        assert "verify_expected_engine_tag" in when


@pytest.mark.integration
class TestVerifyAutostartLaunchPolicy:
    """The verify mirror applies the same launch-policy split (AD-32)."""

    _PATH = _ANSIBLE_DIR / "playbooks" / "verify.yaml"

    @staticmethod
    def _run(
        tmp: Path, mutate: Callable[[Path], None] | None = None
    ) -> tuple[subprocess.CompletedProcess[str], Path]:
        home = tmp / "home"
        xdg = tmp / "xdg"
        install = tmp / "install"
        state_home = tmp / "state-home"
        cache_home = tmp / "cache-home"
        home.mkdir()
        xdg.mkdir()
        install.mkdir()
        bin_dir = _write_stub_binaries(home)
        _build_provisioned_layout(home, xdg, install, state_home, cache_home)
        autostart = install / "config" / "hypr" / "autostart.lua"
        if mutate is not None:
            mutate(autostart)
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        env = _test_env(
            HOME=str(home),
            XDG_CONFIG_HOME=str(xdg),
            XDG_STATE_HOME=str(state_home),
            XDG_CACHE_HOME=str(cache_home),
            ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
            PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
        )
        result = subprocess.run(
            [
                ansible_playbook,
                str(TestVerifyAutostartLaunchPolicy._PATH),
                "-e",
                f"install_dir={install}",
                "-e",
                f"manifests_dir={manifests_dir()}",
                *_cli_tags_extra_vars(),
                *_system_fixture_extra_vars(tmp),
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )
        return result, install

    def test_always_zero_and_on_demand_one_pass(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            result, install = self._run(Path(raw))
            assert result.returncode == 0, result.stdout + result.stderr
            assert "failed=0" in result.stdout, result.stdout
            content = (install / "config" / "hypr" / "autostart.lua").read_text(
                encoding="utf-8"
            )
            for identity in ("ags", "notifications"):
                assert content.count(f"--expect-instance {identity}") == 0
            for identity in ("capture", "clipboard"):
                assert content.count(f"--expect-instance {identity}") == 1
            user_units = Path(raw) / "home" / ".config" / "systemd" / "user"
            for unit_name in (
                "dotfiles-ags-bar.service",
                "dotfiles-ags-notifications.service",
            ):
                assert (user_units / unit_name).is_file()
                assert (
                    user_units / "default.target.wants" / unit_name
                ).is_symlink()

    def test_always_on_app_with_an_autostart_line_fails(self) -> None:
        def mutate(path: Path) -> None:
            path.write_text(
                path.read_text(encoding="utf-8")
                + '    hl.exec_cmd("bash -lc \'$HOME/.local/bin/ags-run-locked '
                "--expect-instance ags'\")\n",
                encoding="utf-8",
            )

        with tempfile.TemporaryDirectory() as raw:
            result, _ = self._run(Path(raw), mutate)
            assert result.returncode != 0
            assert (
                "assert a launch 'always' app is never autostarted"
                in result.stdout
            ), result.stdout + result.stderr

    def test_on_demand_missing_autostart_line_fails(self) -> None:
        def mutate(path: Path) -> None:
            path.write_text(
                "".join(
                    line
                    for line in path.read_text(encoding="utf-8").splitlines(
                        keepends=True
                    )
                    if "--expect-instance capture" not in line
                ),
                encoding="utf-8",
            )

        with tempfile.TemporaryDirectory() as raw:
            result, _ = self._run(Path(raw), mutate)
            assert result.returncode != 0
            assert (
                "assert on-demand autostart launches the identity once under the "
                "shared lock"
            ) in result.stdout, result.stdout + result.stderr


@pytest.mark.integration
class TestVerifyRuntime:
    """Real ``ansible-playbook verify.yaml`` runs against a synthetic machine.

    Marked ``integration`` (the marker this project uses for tests that need a
    real ansible-playbook): each case runs the whole verify playbook, so the
    default fast gate excludes them and ``make test-integration`` runs them.
    The cross-checkout proof (`dotfiles-provision verify --manifests-dir ...`)
    is the same layer executed against the real composition.
    """

    _PATH = _ANSIBLE_DIR / "playbooks" / "verify.yaml"

    def test_verify_passes_on_a_provisioned_machine(self) -> None:
        """Regression guard (2.10/2.11 discipline): structural tests alone
        cannot prove verify isn't vacuous. Build a minimal provisioned
        "machine" (spine incl. config/ subtree, assets, palette, settings +
        spine targets in the spine, compositor configs, config copies, the
        ~/.config symlinks into the spine, stub binaries) and assert the real
        verify.yaml run passes; then DELETE one criterion element and assert
        the re-run FAILS loudly (negative lock: verify is not vacuous)."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )

            def run() -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [
                        ansible_playbook,
                        str(self._PATH),
                        "-e",
                        f"install_dir={install}",
                        "-e",
                        f"manifests_dir={manifests_dir()}",
                        *_cli_tags_extra_vars(),
                        *_system_fixture_extra_vars(Path(tmp)),
                    ],
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=300,
                )

            first = run()
            assert first.returncode == 0, first.stdout + first.stderr
            assert "failed=0" in first.stdout, (
                "verify must report zero failed tasks on a provisioned machine; "
                "recap:\n" + first.stdout
            )

            # v3 verify reads the palette through current/palette/, so the
            # negative lock must remove the file that path actually resolves
            # to (the generation-root symlink is no longer asserted).
            (state_home / "dotfiles" / "current" / "palette" / "colors.conf").unlink()
            second = run()
            assert second.returncode != 0, (
                "verify must FAIL after a criterion element is removed "
                "(negative lock — the gate is not vacuous); recap:\n" + second.stdout
            )

    def _run_verify(
        self, tmp: Path, install: Path, env: dict[str, str]
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                shutil.which("ansible-playbook") or "ansible-playbook",
                str(self._PATH),
                "-e",
                f"install_dir={install}",
                "-e",
                f"manifests_dir={manifests_dir()}",
                *_cli_tags_extra_vars(),
                *_system_fixture_extra_vars(tmp),
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )

    def _rewrite_manifest_host(
        self, state_home: Path, mutate: str
    ) -> None:
        manifest_path = state_home / "dotfiles" / "current" / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        fingerprint = "1" * 64
        manifest["host"] = {
            "source": "hyprland",
            "version": 1,
            "fingerprint": fingerprint,
            "defaults": {
                "surface.window.radius": 12,
                "surface.window.border-width": 1.5,
                "surface.panel.radius": 0,
                "surface.panel.border-width": 1,
            },
        }
        manifest["intent"]["host"] = (
            "2" * 64 if mutate == "fingerprint-mismatch" else fingerprint
        )
        if mutate == "host-without-intent":
            del manifest["intent"]["host"]
        manifest_path.write_text(json.dumps(manifest) + "\n")

    def test_verify_accepts_a_host_bearing_generation(self) -> None:
        """contracts v0.14.0: the optional host block is valid runtime output."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install, _home, _bin_dir, env = _synthetic_verify_machine(root)
            self._rewrite_manifest_host(Path(env["XDG_STATE_HOME"]), "valid")
            result = self._run_verify(root, install, env)
            assert result.returncode == 0, result.stdout + result.stderr
            assert "failed=0" in result.stdout, result.stdout

    def _rewrite_manifest_artifacts(self, state_home: Path, mutate: str) -> None:
        manifest_path = state_home / "dotfiles" / "current" / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        if mutate == "missing-file":
            (state_home / "dotfiles" / "current" / "appearance" / "rofi.rasi").unlink()
        elif mutate == "fake-css":
            artifact = manifest["appearance"]["artifacts"][0]
            artifact["path"] = "appearance/rofi.css"
            (state_home / "dotfiles" / "current" / "appearance" / "rofi.css").write_text(
                "/* fake */\n"
            )
        elif mutate == "target-consumer-collision":
            manifest["appearance"]["artifacts"][0]["consumer"] = "gtk3"
            manifest["appearance"]["artifacts"][0]["path"] = "appearance/gtk3.rasi"
            (state_home / "dotfiles" / "current" / "appearance" / "gtk3.rasi").write_text(
                "* { surface: transparent; }\n"
            )
        manifest_path.write_text(json.dumps(manifest) + "\n")

    @pytest.mark.parametrize(
        "mutation", ["missing-file", "fake-css", "target-consumer-collision"]
    )
    def test_verify_rejects_a_broken_generation_artifact(
        self, mutation: str
    ) -> None:
        """F-4.3/no-fake-CSS: a missing, `.css`-named or target-colliding
        artifact must fail the committed-generation gate."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install, _home, _bin_dir, env = _synthetic_verify_machine(root)
            self._rewrite_manifest_artifacts(
                Path(env["XDG_STATE_HOME"]), mutation
            )
            result = self._run_verify(root, install, env)
            combined = result.stdout + result.stderr
            assert result.returncode != 0, combined
            assert "complete v3 generation" in combined, combined

    @pytest.mark.parametrize("mutation", ["fingerprint-mismatch", "host-without-intent"])
    def test_verify_rejects_a_malformed_host_block(self, mutation: str) -> None:
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install, _home, _bin_dir, env = _synthetic_verify_machine(root)
            self._rewrite_manifest_host(Path(env["XDG_STATE_HOME"]), mutation)
            result = self._run_verify(root, install, env)
            assert result.returncode != 0, result.stdout + result.stderr
            assert "malformed host block" in (result.stdout + result.stderr), (
                result.stdout + result.stderr
            )

    def test_engine_tag_is_asserted_against_the_pin(self) -> None:
        """R-17 execution proof: the tagged pair reads the installed console
        and compares it to `expected_engine_tag`; a matching pin is green and
        a different pin fails naming both versions. `--tags engine` runs only
        the R-17 tasks (the rest of verify needs a provisioned machine)."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = home / ".local" / "bin"
            bin_dir.mkdir(parents=True)
            engine = bin_dir / "dotfiles-provision"
            engine.write_text("#!/bin/sh\nprintf '9.9.9\\n'\n")
            engine.chmod(0o755)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )

            def run(expected: str | None) -> subprocess.CompletedProcess[str]:
                command = [
                    ansible_playbook,
                    str(self._PATH),
                    "--tags",
                    "engine",
                ]
                if expected is not None:
                    command += ["-e", f"expected_engine_tag={expected}"]
                return subprocess.run(
                    command, capture_output=True, text=True, env=env, timeout=300
                )

            matching = run("v9.9.9")
            assert matching.returncode == 0, matching.stdout + matching.stderr
            assert "failed=0" in matching.stdout, matching.stdout

            mismatch = run("v1.2.3")
            combined = mismatch.stdout + mismatch.stderr
            assert mismatch.returncode != 0, (
                "verify must FAIL when the installed engine is not the "
                "composition's pin; recap:\n" + combined
            )
            assert "1.2.3" in combined and "9.9.9" in combined, (
                "the failure must name both the expected pin and the observed "
                "version; recap:\n" + combined
            )

    def test_desktop_layer3_passes_then_fails_on_a_missing_entry(self) -> None:
        """AD-10 layer 3 negative lock: the deployed desktop set is asserted, so
        deleting one entry (the shape of a skipped entry, or a role that never
        ran) must fail verify rather than leave a silently missing menu item.

        The run starts AT the layer-3 block on purpose: this test isolates the
        desktop gate from the other 170+ verify tasks (the full role green path
        is asserted by test_verify_passes_on_a_provisioned_machine). Everything
        from the desktop block on runs for real, and the clean run is asserted
        first so the failure cannot be vacuous.
        """
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            install, home, _bin_dir, env = _synthetic_verify_machine(Path(tmp))

            def run() -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [
                        ansible_playbook,
                        str(self._PATH),
                        "-e",
                        f"install_dir={install}",
                        "-e",
                        f"manifests_dir={manifests_dir()}",
                        *_cli_tags_extra_vars(),
                        "--start-at-task",
                        "Check deployed desktop entries exist",
                    ],
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=300,
                )

            clean = run()
            assert clean.returncode == 0, clean.stdout[-4000:] + clean.stderr[-2000:]

            (home / ".local" / "share" / "applications" / "code.desktop").unlink()
            missing = run()
            assert missing.returncode != 0, (
                "verify must FAIL when a deployed desktop entry is absent; "
                "recap:\n" + missing.stdout[-4000:]
            )
            assert "code.desktop" in missing.stdout, (
                "the failure must name the missing entry; recap:\n"
                + missing.stdout[-4000:]
            )

    def test_desktop_layer3_fails_when_a_deployed_exec_binary_does_not_resolve(self) -> None:
        """AD-10 layer 3 negative lock: the Exec probe reads the DEPLOYED file, so
        an entry whose launcher is not on PATH fails verify even though every file
        exists. This is the dead-menu-entry failure AD-10 exists to catch, and it
        must not be green just because the corpus is fine. Same start-at-task
        isolation as the test above."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            install, home, _bin_dir, env = _synthetic_verify_machine(Path(tmp))
            broken = home / ".local" / "share" / "applications" / "code.desktop"
            broken.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Visual Studio Code\n"
                "Exec=definitely-not-installed --flag %F\n"
                "TryExec=code\n"
                "Icon=vscode\n"
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    "--start-at-task",
                    "Check deployed desktop entries exist",
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            combined = result.stdout + result.stderr
            assert result.returncode != 0, (
                "verify must FAIL when a deployed entry's Exec binary does not "
                "resolve; recap:\n" + combined[-4000:]
            )
            assert "code.desktop" in combined and "definitely-not-installed" in combined, (
                "the failure must name the entry and the binary; recap:\n"
                + combined[-4000:]
            )

    def test_verify_fails_when_parse_gate_binary_fails(self) -> None:
        """Negative lock for the settings parse gates (review finding
        2026-08-13): a stub CLI that exits NON-ZERO must make verify FAIL —
        the parse gates are real gates, not stubbed-green. Previously the
        stubs exited 0 unconditionally, so a broken gate (or wrong --config
        path) would go green; this proves the weg/itr rc asserts bite."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            # Make the WEG stub fail on `weg info` (itr stays green — only
            # the WEG gate is tripped, proving that specific rc assert is a
            # real gate). `--version` still reports the pinned contract so the
            # earlier AD-11 handshake passes and the failure is attributable to
            # the parse gate, not to a stale-CLI assertion.
            contract = render_pin(_vars()["verify_weg_contract_version"])
            (bin_dir / "weg").write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "--version" ]; then\n'
                f'  echo "weg {contract} (contract {contract})"; exit 0\n'
                "fi\n"
                "exit 1\n"
            )
            (bin_dir / "weg").chmod(0o755)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL when a parse-gate CLI exits non-zero (the "
                "rc asserts are real gates, not stubbed green); recap:\n" + result.stdout
            )
            assert (
                "verify_weg_gate" in result.stdout
                or "one of the rendered settings" in result.stdout
            ), "the failure must be the settings parse-gate assert"

    def test_verify_fails_when_dunst_is_not_masked(self) -> None:
        """Negative lock for the dunst gate: the notifications overlay owns
        org.freedesktop.Notifications, so a stopped-but-ENABLED (or running)
        dunst would respawn at login and steal the bus name. The gui_tools
        masking tasks are `failed_when: false` (provisioning must not break on
        a machine without systemd --user), so verify is the only place this can
        be caught — prove it actually bites: report dunst as enabled/active and
        expect verify to FAIL."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            # Model a machine where gui_tools' masking never took effect.
            # bluetooth.service stays enabled/active (an unrelated provisioned
            # unit) so the failure is attributable to dunst, not the new gate.
            (bin_dir / "systemctl").write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "is-active" ] && [ "$2" = "NetworkManager" ]; then\n'
                '  echo active; exit 0\n'
                "fi\n"
                'if [ "$1" = "is-enabled" ] && [ "$2" = "bluetooth.service" ]; then\n'
                '  echo enabled; exit 0\n'
                "fi\n"
                'if [ "$1" = "is-active" ] && [ "$2" = "bluetooth.service" ]; then\n'
                '  echo active; exit 0\n'
                "fi\n"
                'if [ "$2" = "is-enabled" ]; then echo enabled; exit 0; fi\n'
                'if [ "$2" = "is-active" ]; then echo active; exit 0; fi\n'
                # Polkit agent unit stays reported (unrelated to the dunst
                # under test) so the failure is attributable to dunst.
                'if [ "$1" = "--user" ] && [ "$2" = "list-unit-files" ]; then\n'
                '  echo "hyprpolkitagent.service enabled"; exit 0\n'
                "fi\n"
                "exit 1\n"
            )
            (bin_dir / "systemctl").chmod(0o755)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL when dunst is not masked (the notifications "
                "overlay cannot own the bus otherwise); recap:\n" + result.stdout
            )
            assert "not masked" in result.stdout or "still active" in result.stdout, (
                "the failure must be the dunst mask/active assert; recap:\n"
                + result.stdout
            )

    def test_verify_fails_when_ags_overlay_is_down(self) -> None:
        """Negative lock for the always-on AGS gate: gui_tools quits every
        managed AGS instance (to re-bundle the placed sources) and restarts the
        always-on subset; both halves are `failed_when: false`, so verify is the
        only place a regression is caught. The notification overlay is the
        session's only notification daemon (dunst is masked), so a machine whose
        overlay never came back drops every notification silently. Model that
        machine (`ags list` omits notifications) and expect verify to FAIL."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            # Model a machine where the overlay was quit and never restarted:
            # the bar is up, the overlay is gone.
            (bin_dir / "ags").write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "list" ]; then printf "ags\\n"; exit 0; fi\n'
                "exit 0\n"
            )
            (bin_dir / "ags").chmod(0o755)
            # Simulate a Hyprland session (hyprctl reachable) so the
            # session-aware gate is active — without IPC the gate passes
            # vacuously and this negative lock could never trip.
            (bin_dir / "hyprctl").write_text("#!/bin/sh\nexit 0\n")
            (bin_dir / "hyprctl").chmod(0o755)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL when an always-on AGS instance is not running "
                "(the overlay down drops every notification); recap:\n"
                + result.stdout
            )
            assert "not running" in result.stdout or "always-on AGS" in result.stdout, (
                "the failure must be the always-on AGS assert; recap:\n"
                + result.stdout
            )

    def test_verify_fails_when_directory_handler_is_wrong(self) -> None:
        """Negative lock for the directory-handler gate: "Show in folder"
        xdg-opens the recording's parent directory, so a machine whose
        inode/directory default is not the file manager would open the wrong
        app (it opened a terminal live, because the mime database resolved to
        kitty-open.desktop). Prove the gate bites by reporting kitty and
        expecting verify to FAIL."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            # Model a machine where the gui_tools xdg-mime step never ran: the
            # mime database resolves the directory handler to the terminal.
            (bin_dir / "xdg-mime").write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "query" ]; then echo kitty-open.desktop; exit 0; fi\n'
                "exit 1\n"
            )
            (bin_dir / "xdg-mime").chmod(0o755)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL when inode/directory does not resolve to the "
                "file manager; recap:\n" + result.stdout
            )
            assert "inode/directory handler" in result.stdout, (
                "the failure must be the directory-handler assert; recap:\n"
                + result.stdout
            )

    def test_verify_fails_when_settings_reference_missing_dir(self) -> None:
        """Negative lock for the dynamic spine-target gate (review finding
        2026-08-13): a rendered settings.toml whose spine path points at a
        MISSING directory must FAIL verify — even though the file parses and
        every static target exists. This is the parse ≠ works proof: the gate
        reads the rendered files, it cannot go green on a wrong render."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            # Mis-render the TPR settings to point at a directory that does
            # NOT exist (still valid TOML — the file parses fine). The file
            # lives in the SPINE (config-in-spine); the ~/.config symlink
            # exposes it to the tools.
            (install / "config" / "theme-producer" / "settings.toml").write_text(
                f'[output]\ndirectory = "{install}/generated/missing-dir"\n'
            )

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL when a rendered settings file references a "
                "MISSING spine path (parse ≠ works — the gate reads the "
                "rendered files, not a static list); recap:\n" + result.stdout
            )

    def test_verify_criterion_6_checks_current_only(self) -> None:
        """Epic 4 current-only: criterion 6 PASSES on the fixture's runtime
        palette (symlink chain state_home/dotfiles/current/ →
        cache/palettes/, exercising the explicit follow: true resolution),
        and FAILS again when a current/ file is removed (negative lock: the
        gate is not vacuous — there is no generated/ fallback anymore)."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )

            def run() -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [
                        ansible_playbook,
                        str(self._PATH),
                        "-e",
                        f"install_dir={install}",
                        "-e",
                        f"manifests_dir={manifests_dir()}",
                        *_cli_tags_extra_vars(),
                        *_system_fixture_extra_vars(Path(tmp)),
                    ],
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=300,
                )

            seeded = run()
            assert seeded.returncode == 0, (
                "verify must PASS on a seeded machine (runtime palette in "
                "state_home/dotfiles/current/, Epic 4); recap:\n" + seeded.stdout
            )

            (state_home / "dotfiles" / "current" / "colors.conf").unlink()
            no_palette = run()
            assert no_palette.returncode != 0, (
                "verify must FAIL when a palette file is missing from "
                "current/ (negative lock — current-only has no fallback); "
                "recap:\n" + no_palette.stdout
            )

    def test_verify_fails_when_a_rofi_palette_link_is_missing(self) -> None:
        """BUG-006 negative lock: remove the rofi consumer link from an
        otherwise provisioned machine and verify must fail on the exact
        path (the pre-seed exposure window this ticket closes)."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            state_home = Path(tmp) / "state-home"
            cache_home = Path(tmp) / "cache-home"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            bin_dir = _write_stub_binaries(home)
            _build_provisioned_layout(home, xdg, install, state_home, cache_home)
            (install / "config" / "rofi" / "colors.rasi").unlink()

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                XDG_STATE_HOME=str(state_home),
                XDG_CACHE_HOME=str(cache_home),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
                PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL when the rofi palette consumer link is "
                "missing (BUG-006); recap:\n" + result.stdout
            )
            assert "rofi/colors.rasi" in result.stdout, result.stdout

    def test_verify_fails_when_not_provisioned(self) -> None:
        """Hardening: machine, not repo. Run verify.yaml against a bare temp
        HOME/XDG/install (no spine, no configs, no binaries) and assert the run
        FAILS — the gate cannot go green on an unprovisioned machine even when
        the repo checkout exists."""
        ansible_playbook = shutil.which("ansible-playbook")
        if ansible_playbook is None:
            pytest.skip("ansible-playbook not installed; skipping execution test")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            xdg = Path(tmp) / "xdg"
            install = Path(tmp) / "install"
            home.mkdir()
            xdg.mkdir()
            install.mkdir()

            env = _test_env(
                HOME=str(home),
                XDG_CONFIG_HOME=str(xdg),
                ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
            )
            result = subprocess.run(
                [
                    ansible_playbook,
                    str(self._PATH),
                    "-e",
                    f"install_dir={install}",
                    "-e",
                    f"manifests_dir={manifests_dir()}",
                    *_cli_tags_extra_vars(),
                    *_system_fixture_extra_vars(Path(tmp)),
                ],
                capture_output=True,
                text=True,
                env=env,
                timeout=300,
            )
            assert result.returncode != 0, (
                "verify must FAIL on an unprovisioned machine (hardening: "
                "machine, not repo); recap:\n" + result.stdout
            )


def _synthetic_verify_machine(tmp: Path) -> tuple[Path, Path, Path, dict[str, str]]:
    """Build the provisioned "machine" + env one verify run asserts against.

    Returns ``(install, home, bin_dir, env)``. Shared by the layer-3 negative
    locks so each test mutates exactly one artifact of the same fixture instead of
    rebuilding a slightly different machine.
    """
    home = tmp / "home"
    xdg = tmp / "xdg"
    install = tmp / "install"
    state_home = tmp / "state-home"
    cache_home = tmp / "cache-home"
    home.mkdir()
    xdg.mkdir()
    install.mkdir()
    bin_dir = _write_stub_binaries(home)
    _build_provisioned_layout(home, xdg, install, state_home, cache_home)
    env = _test_env(
        HOME=str(home),
        XDG_CONFIG_HOME=str(xdg),
        XDG_STATE_HOME=str(state_home),
        XDG_CACHE_HOME=str(cache_home),
        ANSIBLE_CONFIG=str(_ANSIBLE_DIR / "ansible.cfg"),
        PATH=f"{bin_dir}:{os.environ.get('PATH', '')}",
    )
    return install, home, bin_dir, env


def _system_fixture_extra_vars(tmp: Path) -> list[str]:
    """Seed rootless fixtures for fixed system paths and return `-e` overrides.

    Production reads /etc/sddm.conf.d/10-dotfiles.conf and the root-owned Pixie
    checkout under /usr/share/sddm, plus the gnome-keyring D-Bus activation
    file under /usr/share/dbus-1/services (REQ-046). The synthetic machine
    substitutes temp paths so the REAL verify task bodies run the same
    assertions without root. `weston` itself is a stub on PATH (see
    `_write_stub_binaries`).
    """
    root = tmp / "display-manager"
    conf = root / "10-dotfiles.conf"
    conf.parent.mkdir(parents=True, exist_ok=True)
    conf.write_text(
        "[General]\n"
        "DisplayServer=wayland\n"
        "GreeterEnvironment=QT_QPA_PLATFORM=wayland\n"
        "\n"
        "[Wayland]\n"
        "CompositorCommand=weston --shell=kiosk\n"
        "\n"
        "[Theme]\n"
        "Current=pixie\n"
    )
    secret_service = root / "org.freedesktop.secrets.service"
    secret_service.write_text(
        "[D-BUS Service]\n"
        "Name=org.freedesktop.secrets\n"
        "Exec=/usr/bin/gnome-keyring-daemon --start --components=secrets\n"
    )
    pixie = root / "pixie"
    pixie.mkdir(parents=True, exist_ok=True)
    qml = pixie / "Main.qml"
    qml.write_text("interval: 0\n")
    git_env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }
    if not (pixie / ".git").exists():
        for command in (
            ["git", "init", "-q", str(pixie)],
            ["git", "-C", str(pixie), "add", "Main.qml"],
            ["git", "-C", str(pixie), "commit", "-q", "-m", "verify fixture"],
        ):
            subprocess.run(command, check=True, capture_output=True, env=git_env)
    sha = subprocess.run(
        ["git", "-C", str(pixie), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        env=git_env,
    ).stdout.strip()
    return [
        "-e",
        f"verify_sddm_conf={conf}",
        "-e",
        f"verify_pixie_themedir={pixie}",
        "-e",
        f"verify_pixie_main_qml={qml}",
        "-e",
        f"verify_pixie_repo_ref={sha}",
        "-e",
        f"verify_secret_service_dbus_file={secret_service}",
    ]


def _cli_tags_extra_vars() -> list[str]:
    """The `cli_tools_tags` fact a real bootstrap already has by verify time.

    REQ-014: verify derives every CLI pin from that fact, so a direct
    `verify.yaml` run (as these execution tests do) must supply it the same way
    the `cli_tools` role would — from the composition manifest.
    """
    return ["-e", json.dumps({"cli_tools_tags": cli_tool_tags()})]


def _test_env(**overrides: str) -> dict[str, str]:
    """A scrubbed env for playbook subprocesses (review findings 2026-08-12 and
    2026-08-13): drop ambient ANSIBLE_* vars (a developer's ANSIBLE_INVENTORY /
    ANSIBLE_ROLES_PATH / etc. would otherwise silently override ansible.cfg)
    AND ambient XDG_STATE_HOME/XDG_CACHE_HOME/XDG_BIN_HOME/UV_TOOL_BIN_DIR (a
    developer's real XDG state/cache/bin dirs would make verify_xdg_* resolve
    against the HOST instead of the temp machine, and the CLI-tool PATH prepend
    would target the wrong bin dir) — then apply the explicit overrides."""
    drop_prefixes = ("ANSIBLE_", "XDG_", "UV_TOOL_")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop_prefixes)}
    env.update(overrides)
    return env


def _write_stub_binaries(home: Path) -> Path:
    """Stub hyprland/hyprpaper/ags/weg/itr as executable `#!/bin/sh`
    scripts in home/.local/bin that exit 0 — so `command -v` + the weg/itr
    parse gates pass without installing real CLIs. Also stub `systemctl` so the
    NetworkManager-active gate (criterion-2 sibling) passes on the synthetic
    machine: report `NetworkManager` as active."""
    bin_dir = home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    for name in ("hyprland", "hyprpaper", "power-options-gtk", "weg", "itr", "tpr", "dotfiles-runtime", "wpctl", "pavucontrol", "playerctl", "grim", "slurp", "wl-copy", "wl-paste", "hyprlock", "hypridle", "nvim", "antigravity-ide", "code", "devin-desktop", "copilot", "codex", "kitty", "tidal-hifi", "weston", "evolution", "gnome-keyring-daemon"):
        stub = bin_dir / name
        stub.write_text("#!/bin/sh\nexit 0\n")
        stub.chmod(0o755)
    # ags: the verify role asserts the always-on AGS instances are on the bus
    # (`ags list`), so the stub reports the provisioned instance names. The bar
    # and the notification overlay are the always-on pair.
    ags = bin_dir / "ags"
    ags.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "list" ]; then printf "ags\\nnotifications\\n"; exit 0; fi\n'
        "exit 0\n"
    )
    ags.chmod(0o755)
    # The shared AGS launch-lock wrapper (AD-28) is installed by cli_tools and
    # asserted as one of the keybind-invoked executables.
    wrapper = bin_dir / "ags-run-locked"
    wrapper.write_text("#!/bin/sh\nexit 0\n")
    wrapper.chmod(0o755)
    # weg/itr: the pinned-CLI handshake asserts `contract <x>` in
    # `--version` stdout. The generic exit-0 stub above cannot satisfy that.
    verify_vars = _vars()
    for cli_name in ("weg", "itr"):
        contract = render_pin(verify_vars[f"verify_{cli_name}_contract_version"])
        stub = bin_dir / cli_name
        stub.write_text(
            "#!/bin/sh\n"
            f'echo "{cli_name} {contract} (contract {contract})"\n'
            "exit 0\n"
        )
        stub.chmod(0o755)
    # tpr's `--version` prints ONLY the package version (no contract token);
    # verify asserts it equals the tag minus `v`, derived from cli_tools_tags.
    tpr_stub = bin_dir / "tpr"
    tpr_stub.write_text(
        "#!/bin/sh\n"
        f'if [ "$1" = "--version" ]; then echo "'
        f'{render_pin(verify_vars["verify_tpr_version"]).removeprefix("v")}"; exit 0; fi\n'
        'if [ "$1" = "generate" ]; then\n'
        '  prev=""; out=""\n'
        '  for arg in "$@"; do\n'
        '    [ "$prev" = "--output-dir" ] && out="$arg"\n'
        '    prev="$arg"\n'
        '  done\n'
        '  [ -n "$out" ] && mkdir -p "$out"\n'
        '  for f in colors.yaml colors.conf colors.gtk.css colors.adw.css '
        "colors.sequences colors.rasi colors.kitty colors.btop.theme; do\n"
        '    : > "$out/$f"\n'
        '  done\n'
        "fi\n"
        "exit 0\n"
    )
    tpr_stub.chmod(0o755)
    # The runtime has no `--version` flag and no contract token: `version`
    # prints the package version, and verify asserts it equals the tag minus `v`.
    runtime_stub = bin_dir / "dotfiles-runtime"
    runtime_stub.write_text(
        "#!/bin/sh\n"
        f'if [ "$1" = "version" ]; then echo "'
        f'{render_pin(verify_vars["verify_runtime_tool_version"])}"; exit 0; fi\n'
        "exit 0\n"
    )
    runtime_stub.chmod(0o755)
    # The pinned image legs run `<engine> image inspect <ref>`; stub both
    # engines so the assertion reads the reference, not the host's runtime.
    for engine in ("podman", "docker"):
        engine_stub = bin_dir / engine
        engine_stub.write_text("#!/bin/sh\nexit 0\n")
        engine_stub.chmod(0o755)
    sysctl = bin_dir / "systemctl"
    sysctl.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "is-active" ] && [ "$2" = "NetworkManager" ]; then\n'
        '  echo active; exit 0\n'
        "fi\n"
        # bluetooth.service: the packages role enables + starts it after the
        # bluez install (settings-panel-provisioning gate). Report it enabled
        # and active so the synthetic machine passes.
        'if [ "$1" = "is-enabled" ] && [ "$2" = "bluetooth.service" ]; then\n'
        '  echo enabled; exit 0\n'
        "fi\n"
        'if [ "$1" = "is-active" ] && [ "$2" = "bluetooth.service" ]; then\n'
        '  echo active; exit 0\n'
        "fi\n"
        # Audio user units (add-pipewire-audio-control): the packages role
        # enables them GLOBALLY (`systemctl --global enable`), so verify checks
        # `--global is-enabled`. Report enabled so the synthetic machine passes.
        'if [ "$1" = "--global" ] && [ "$2" = "is-enabled" ]; then\n'
        '  echo enabled; exit 0\n'
        "fi\n"
        # Masked/stopped dunst, as a provisioned machine must be: the verify
        # role asserts BOTH (masked so it cannot respawn, inactive so it is not
        # holding org.freedesktop.Notifications). Modelled with the real exit
        # codes — is-enabled returns 1 for a masked unit, is-active 3 for an
        # inactive one — so the assertions compare stdout, not rc.
        'if [ "$1" = "--user" ] && [ "$2" = "is-enabled" ] && [ "$3" = "dunst.service" ]; then\n'
        '  echo masked; exit 1\n'
        "fi\n"
        'if [ "$1" = "--user" ] && [ "$2" = "is-active" ] && [ "$3" = "dunst.service" ]; then\n'
        '  echo inactive; exit 3\n'
        "fi\n"
        # Polkit agent (portals key): verify gates the hyprpolkitagent user unit
        # via `systemctl --user list-unit-files` (it ships no PATH binary).
        # Report it so the synthetic machine passes.
        'if [ "$1" = "--user" ] && [ "$2" = "list-unit-files" ]; then\n'
        '  echo "hyprpolkitagent.service enabled"; exit 0\n'
        "fi\n"
        "exit 1\n"
    )
    sysctl.chmod(0o755)
    # pacman: the verify role gates the AstalNotifd binding package (capture-
    # notifications) and the AstalWp binding (settings-panel-provisioning) via
    # `pacman -Q`. Stub it so the synthetic machine passes hermetically (the
    # stub dir shadows the real pacman on PATH) — report every gated package as
    # installed.
    pacman = bin_dir / "pacman"
    pacman.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "-Q" ]; then\n'
        '  case "$2" in\n'
        '    libastal-notifd-git) echo "libastal-notifd-git r973.e07013e-1"; exit 0 ;;\n'
        '    libastal-wireplumber-git) echo "libastal-wireplumber-git r776.c1bd89a-1"; exit 0 ;;\n'
        '    pipewire-audio) echo "pipewire-audio 1:1.6.8-1"; exit 0 ;;\n'
        "  esac\n"
        "fi\n"
        "exit 1\n"
    )
    pacman.chmod(0o755)
    # brightnessctl: the settings panel's Display slider drives it, so verify
    # runs `brightnessctl -m` (read) as the user. Stubbed so the synthetic
    # machine is hermetic (a real brightnessctl would query the HOST's
    # backlight); emit a well-formed machine-readable line.
    backlight = bin_dir / "brightnessctl"
    backlight.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "-m" ]; then\n'
        '  echo "intel_backlight,backlight,96000,100%,96000"; exit 0\n'
        "fi\n"
        "exit 1\n"
    )
    backlight.chmod(0o755)
    # xdg-mime: the verify role gates the inode/directory default handler (the
    # capture tool's "Show in folder" opens a directory). Stubbed so the
    # synthetic machine is hermetic — a real xdg-mime would query the HOST's
    # mime database — and reports the provisioned value.
    xdg = bin_dir / "xdg-mime"
    xdg.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "query" ] && [ "$2" = "default" ] && [ "$3" = "inode/directory" ]; then\n'
        '  echo thunar.desktop; exit 0\n'
        "fi\n"
        "exit 1\n"
    )
    xdg.chmod(0o755)
    # toggle-touchpad: the compositor_configs role (owner decision 2026-09-02)
    # deploys this desktop helper into the bin dir; the verify role asserts its
    # presence (Fn-key binds would silently no-op without it).
    helper = bin_dir / "toggle-touchpad"
    helper.write_text("#!/bin/sh\nexit 0\n")
    helper.chmod(0o755)
    # capture-ui: installed by the cli_tools role, asserted by verify (the
    # keybind launcher). rofi-ui: the SUPER+D open/close toggle launcher. The
    # other four are the remaining keybind-invoked launchers (S4 / AD-10 layer 3:
    # clipboard history, wallpaper picker, icon-mapping editor, btop studio),
    # all rendered by the cli_tools role while legacy or by ags_apps_units after
    # the clipboard flip. capture-tool itself is a SYMLINK into the capture
    # unit at its fixture tag and is created below once the unit fixture exists.
    for name in (
        "capture-ui",
        "rofi-ui",
        "clipboard-ui",
        "wallpaper-selector-ui",
        "icon-color-mapping-editor",
        "btop-theme-studio",
    ):
        stub = bin_dir / name
        stub.write_text("#!/bin/sh\nexit 0\n")
        stub.chmod(0o755)
    # rfkill + bluetoothctl: the verify role asserts the Bluetooth radio is not
    # soft-blocked and the controller is powered (settings panel). Stubbed so
    # the synthetic machine is hermetic — the real binaries would query the
    # HOST's radio.
    rfkill = bin_dir / "rfkill"
    rfkill.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "-o" ] && [ "$2" = "TYPE,SOFT" ] && [ "$3" = "list" ]; then\n'
        '  echo "TYPE           SOFT DEVICE"\n'
        '  echo "bluetooth unblocked hci0"\n'
        '  echo "wlan      unblocked phy1"\n'
        "  exit 0\n"
        "fi\n"
        "exit 1\n"
    )
    rfkill.chmod(0o755)
    btctl = bin_dir / "bluetoothctl"
    btctl.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "show" ]; then\n'
        '  printf "Controller AA:BB:CC:DD:EE:FF (public)\\n\\tPowered: yes\\n"\n'
        "  exit 0\n"
        "fi\n"
        "exit 1\n"
    )
    btctl.chmod(0o755)
    return bin_dir


def _build_provisioned_layout(
    home: Path, xdg: Path, install: Path, state_home: Path, cache_home: Path
) -> None:
    """Create the minimal provisioned + seeded "machine" verify.yaml asserts
    against (Epic 4 single-source): the input-only install-spine subtree
    (no generated/ tree), the five asset outcomes, the three rendered
    settings.toml files in the SPINE (pointing at XDG cache/state), the
    compositor skeletons in the spine, the external ags-platform unit + the
    ags-apps unit with its live-bar and live-pano symlinks, the R2 consumer
    symlink, the
    runtime current/ palette + icons under the state home, the config
    copies in the spine, the XDG state/cache homes, and the
    ~/.config/<name> -> spine symlinks the config-links role creates.
    The spine holds inputs; the runtime state holds every derived artifact."""
    spine_dirs = (
        "wallpapers",
        "icon-templates",
        "icon-mappings",
        "config",
        "config/dotfiles-runtime",
        "config/hypr",
        "config/hyprpaper",
        # Every config/ags* path is a spine SYMLINK into an app tag, created
        # in the all-standalone block below — never a filesystem dir.
        "config/nvim",
        "config/starship",
        "config/wlogout",
        "config/zsh",
        "config/kitty",
        "config/weg",
        "config/itr",
        "config/theme-producer",
        "config/theme-producer/templates",
        "config/gtk-3.0",
        "config/gtk-4.0",
        "config/rofi",
        "config/rofi/launcher",
        "config/btop",
        "config/btop/themes",
    )
    for rel in spine_dirs:
        (install / rel).mkdir(parents=True, exist_ok=True)
    (install / "config" / "weg" / "effects.yaml").write_text("{}\n")
    (install / "config" / "dotfiles-runtime" / "producer.json").write_text(
        '{"schema_version":1,"producer":"tpr","tpr_engine":"native",'
        '"tpr_runtime":"container"}\n'
    )

    (home / ".local" / "state").mkdir(parents=True, exist_ok=True)
    (home / ".cache").mkdir(parents=True, exist_ok=True)
    (cache_home / "dotfiles" / "weg-output").mkdir(parents=True, exist_ok=True)
    (cache_home / "dotfiles" / "weg-tmp").mkdir(parents=True, exist_ok=True)
    (cache_home / "dotfiles" / "itr-output").mkdir(parents=True, exist_ok=True)
    (cache_home / "dotfiles" / "tpr-output").mkdir(parents=True, exist_ok=True)

    (install / "wallpapers" / "default.png").write_bytes(b"\x89PNG")
    # BUG-013: the deployed corpus is the ONE inventory of icon group dirs.
    # Materialize the real v1.5.0 map and every canonical template path
    # (<group>/<state>/<style>/icon.svg) so verify's derived group check runs
    # against the same shape the host has (the old fixture wrote `variants: []`,
    # which is not a group map).
    icon_corpus = yaml.safe_load(
        (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / "icon-consumers"
            / "corpus"
            / "icons.yaml"
        ).read_text()
    )
    (install / "icon-mappings" / "icons.yaml").write_text(
        yaml.safe_dump(icon_corpus, sort_keys=False)
    )
    for group_entry in icon_corpus.values():
        for variant in group_entry.get("variants") or []:
            template = install / "icon-templates" / str(variant["template"])
            template.parent.mkdir(parents=True, exist_ok=True)
            template.write_text("<svg/>\n")
    # S1: the six per-concern duplicates were retired; only the vocabulary ships
    # beside the single group map.
    (install / "icon-mappings" / "defaults.yaml").write_text("{}\n")
    _write_deployed_skins(install)
    # S1/S2: the pinned assets checkout the assets role materializes (AD-6/AD-7).
    # verify asserts the pin file, the six class dirs and (S2) the configs
    # subdirectories the two config roles copy FROM. The tag comes from the var,
    # so a pin bump never leaves this fixture behind.
    assets_tag = str(_vars()["verify_assets_pinned_tag"])
    (install / "assets").mkdir(parents=True, exist_ok=True)
    (install / "assets" / "pinned").write_text(f"{assets_tag}\n")
    for class_name in ("icons", "templates", "configs", "content", "desktop", "skins"):
        (install / "assets" / assets_tag / class_name).mkdir(parents=True, exist_ok=True)
    for configs_subdir in ("hypr", "hyprpaper", "nvim", "rofi", "starship", "wlogout"):
        (install / "assets" / assets_tag / "configs" / configs_subdir).mkdir(
            parents=True, exist_ok=True
        )
    # S4: the desktop class the compositor_configs role reads (applications/,
    # scripts/toggle-touchpad, desktop.yaml). verify asserts these pinned paths.
    desktop_dir = install / "assets" / assets_tag / "desktop"
    (desktop_dir / "applications").mkdir(parents=True, exist_ok=True)
    (desktop_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (desktop_dir / "scripts" / "toggle-touchpad").write_text("#!/bin/sh\nexit 0\n")
    (desktop_dir / "scripts" / "toggle-touchpad").chmod(0o755)
    (desktop_dir / "desktop.yaml").write_text("schema_major: 1\nentries: []\n")
    # S5 (AD-12): the deployed class contracts verify re-reads. Each carries an
    # in-window schema_major, so the fixture proves the pass path.
    (install / "assets" / assets_tag / "icons" / "schema.json").write_text(
        '{"schema_major": 2}\n'
    )
    (install / "assets" / assets_tag / "skins" / "schema.json").write_text(
        '{"schema_major": 2}\n'
    )
    # Pinned CLI checkouts (AD-10): the cli_tools role materializes one
    # tag-qualified checkout per pinned entry and records the pin beside it;
    # verify re-asserts the path, the pin record and the version handshake.
    # Read the tags from the verify mirror so a pin bump never leaves this
    # fixture behind (the previous fixture stopped at the assets block, which
    # is why the runtime verify tests aborted at the itr pin on master).
    verify_vars = _vars()
    for cli_name, version_key in (
        ("weg", "verify_weg_version"),
        ("itr", "verify_itr_version"),
        ("tpr", "verify_tpr_version"),
        ("dotfiles-runtime", "verify_runtime_version"),
    ):
        cli_version = render_pin(verify_vars[version_key])
        (install / "cli-tools" / cli_name / cli_version).mkdir(parents=True, exist_ok=True)
        (install / "cli-tools" / cli_name / "pinned").write_text(f"{cli_version}\n")
    template_schema_dir = install / "assets" / assets_tag / "templates" / "zsh"
    template_schema_dir.mkdir(parents=True, exist_ok=True)
    (template_schema_dir / ".zshrc.vars.schema.json").write_text(
        '{"schema_major": 1}\n'
    )
    # S4 layer 3: the DEPLOYED desktop entries the role copies into
    # $XDG_DATA_HOME/applications. Their Exec binaries are the stub dir on PATH
    # (kitty for the two CLI wrappers), so the Exec-resolution gate is a real
    # pass, not a host dependency.
    applications = home / ".local" / "share" / "applications"
    applications.mkdir(parents=True, exist_ok=True)
    for filename, binary in (
        ("tidal-hifi.desktop", "tidal-hifi"),
        ("antigravity-ide.desktop", "antigravity-ide"),
        ("code.desktop", "code"),
        ("devin-desktop.desktop", "devin-desktop"),
        ("copilot.desktop", "kitty"),
        ("codex.desktop", "kitty"),
    ):
        (applications / filename).write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={filename}\n"
            f"Exec={binary} --flag %F\n"
            f"TryExec={binary}\n"
            "Icon=fixture\n"
        )
    (install / "config" / "theme-producer" / "templates" / "colors.yaml.j2").write_text("x\n")

    (install / "config" / "weg" / "settings.toml").write_text(
        f'[output]\ndirectory = "{cache_home}/dotfiles/weg-output"\n'
        f'[processing]\ntemp_dir = "{cache_home}/dotfiles/weg-tmp"\n'
        "[execution]\nstrict = false\n"
    )
    (install / "config" / "itr" / "settings.toml").write_text(
        f'[output]\noutput_dir = "{cache_home}/dotfiles/itr-output"\n'
        f'[templates]\ndir = "{install}/icon-templates"\n'
        f'[color_scheme]\npath = "{state_home}/dotfiles/current/colors.yaml"\n'
    )
    (install / "config" / "theme-producer" / "settings.toml").write_text(
        f'[output]\ndirectory = "{cache_home}/dotfiles/tpr-output"\n'
    )

    # Runtime-seeded v3 generation (what `wallpaper set` commits): one
    # generations/<genHash>/ directory with a manifest written last, one
    # `current` symlink, and provisioning-owned stable consumer links that name
    # current/palette/... (not a generation-specific path).
    state_root = state_home / "dotfiles"
    gen_hash = "a" * 64
    state_generation = state_root / "generations" / gen_hash
    state_current = state_root / "current"
    state_cache_palette = state_root / "cache" / "palettes" / "abc123"
    state_cache_palette.mkdir(parents=True)
    palette_names = (
        "colors.conf",
        "colors.yaml",
        "colors.gtk.css",
        "colors.adw.css",
        "colors.sequences",
        "colors.kitty",
        "colors.rasi",
        "colors.btop.theme",
    )
    for name in palette_names:
        (state_cache_palette / name).write_text("")
    state_generation.mkdir(parents=True)
    (state_generation / "palette").symlink_to(state_cache_palette)
    for name in palette_names:
        (state_generation / name).symlink_to(Path("palette") / name)
    config_dirs = (
        "ags",
        "ags-notifications",
        "ags-capture",
        "ags-clipboard",
        "ags-wallpaper-selector",
        "ags-icme",
        "ags-btop-studio",
        # W-2.5 / F-4: the non-AGS wlogout/gtk3/gtk4 consumers also get
        # generated CSS sheets.
        "wlogout",
        "gtk3",
        "gtk4",
    )
    appearance = state_generation / "appearance"
    appearance.mkdir()
    (appearance / "tokens.json").write_text("{}\n")
    targets = []
    for config_dir in config_dirs:
        target = appearance / f"{config_dir}.css"
        target.write_text("/* appearance */\n")
        targets.append(
            {"configDir": config_dir, "path": f"appearance/{config_dir}.css"}
        )
    (appearance / "rofi.rasi").write_text("* { surface: transparent; }\n")
    (appearance / "kitty.conf").write_text("font_family monospace\n")
    artifacts = [
        {"consumer": "rofi", "path": "appearance/rofi.rasi", "format": "rasi"},
        {"consumer": "kitty", "path": "appearance/kitty.conf", "format": "conf"},
    ]
    manifest = {
        "version": 3,
        "generationHash": gen_hash,
        "created": {"at": "2026-11-06T00:00:00Z"},
        "committed": {"at": "2026-11-06T00:00:01Z"},
        "layers": {
            "wallpaper": {"entryHash": "b" * 64, "path": "wallpaper"},
            "palette": {"entryHash": "c" * 64, "path": "palette"},
        },
        "skin": {"name": "glass", "entryHash": "d" * 64, "mode": "dark"},
        "appearance": {
            "tokensPath": "appearance/tokens.json",
            "targets": targets,
            "artifacts": artifacts,
        },
        "mode": "dark",
        "intent": {
            "wallpaper": "b" * 64,
            "palette": "c" * 64,
            "skin": "glass",
            "mode": "dark",
        },
        "source": {"kind": "cli", "intentHash": "e" * 64},
    }
    (state_generation / "manifest.json").write_text(json.dumps(manifest) + "\n")
    state_current.symlink_to(Path("generations") / gen_hash)
    # Generations v3 stable links (state_links owns these): gtk/rofi/btop name
    # current/palette/<target>, wlogout names current/appearance/wlogout.css.
    # There is no AGS config pointer and no path through an app tag.
    for rel, base, artifact in (
        ("config/gtk-3.0/colors.css", "palette", "colors.gtk.css"),
        ("config/gtk-4.0/colors.css", "palette", "colors.adw.css"),
        ("config/rofi/colors.rasi", "palette", "colors.rasi"),
        ("config/btop/themes/colors.btop.theme", "palette", "colors.btop.theme"),
        ("config/wlogout/appearance.css", "appearance", "wlogout.css"),
        ("config/gtk-3.0/appearance.css", "appearance", "gtk3.css"),
        ("config/gtk-4.0/appearance.css", "appearance", "gtk4.css"),
        ("config/rofi/appearance.rasi", "appearance", "rofi.rasi"),
        ("config/kitty/appearance.conf", "appearance", "kitty.conf"),
        (
            "config/nvim/lua/dotfiles-appearance.json",
            "appearance",
            "tokens.json",
        ),
    ):
        pointer = install / rel
        pointer.parent.mkdir(parents=True, exist_ok=True)
        pointer.symlink_to(state_current / base / artifact)
    state_cache_icons = state_home / "dotfiles" / "cache" / "icons" / "def456"
    state_cache_icons.mkdir(parents=True)
    # The samples verify asserts (verify_icons_samples): battery-0 predates the
    # panel; the v1.5.0 family corpus splits network into wifi/ethernet/
    # wifi-status and settings-panel into settings/wifi/bluetooth/
    # bluetooth-signal/info/password/hyprmod, so the fixture writes one known
    # render per family; the bluetooth rune/badge pair and the media panel's
    # filled transport glyphs prove the style/surface axis — the fixture IS the
    # machine.
    for sample in (
        "battery-0@wallpaper",
        "battery-100@wallpaper",
        "volume-low@wallpaper",
        "volume-low@dark-glass",
        "microphone-mic-on@wallpaper",
        "settings-panel-wifi",
        "settings-panel-bluetooth-signal-good",
        "settings-panel-hyprmod",
        "wifi-high-default@wallpaper",
        "settings-panel-wifi-signal-full@dark-glass",
        "ethernet-connected-default",
        "wifi-no-internet-default",
        "bluetooth-on@wallpaper",
        "bluetooth-off@wallpaper",
        "bluetooth-on@dark-glass",
        "settings-panel-bluetooth-signal-full",
        "media-transport-panel-play@wallpaper",
        "media-transport-panel-pause@wallpaper",
    ):
        (state_cache_icons / f"{sample}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"></svg>'
        )
    (state_generation / "icons").symlink_to(state_cache_icons, target_is_directory=True)

    for lua in (
        "hyprland.lua",
        "keybindings.lua",
        "monitors.lua",
        "general.lua",
        "autostart.lua",
        "window-rules.lua",
        "animations.lua",
        "input.lua",
        "decoration.lua",
        "cursor.lua",
        "env-variables.lua",
    ):
        (install / "config" / "hypr" / lua).write_text("")
    (install / "config" / "hyprpaper" / "hyprpaper.conf").write_text("")
    # rofi launcher skeleton (compositor_configs role, add-rofi-app-launcher).
    # F-4.2: one palette import, then the generated rasi artifact LAST.
    (install / "config" / "rofi" / "launcher" / "config.rasi").write_text(
        '@import "../colors.rasi"\n'
        '@import "../appearance.rasi"\n'
        "\n"
        "configuration { modes: \"drun\"; }\n"
        "window { background-color: @surface; }\n"
    )
    # The capture instance's generated icons.json lands THROUGH the live-capture
    # symlink (into the unit's capture-tool/); it is written in the ags-apps unit
    # block below, after that link exists.
    # Every AGS app's spine path is a symlink into its immutable tag; the
    # all-standalone block below creates all of them.
    # The ags-platform unit + shared-ancestor shortcut (spine AD-17/AD-23):
    # installed by the ags_platform role as ONE versioned unit, NOT mirrored
    # per file under config/ags. The fixture mirrors verify_ags_platform_unit_dir
    # / _pin_file / _shortcut so the criterion asserts have something to pass on.
    unit = install / "ags-platform" / "v1.9.2"
    (unit / "ports").mkdir(parents=True, exist_ok=True)
    (unit / "adapters").mkdir(parents=True, exist_ok=True)
    (unit / "package.json").write_text("{}")
    (unit / "index.ts").write_text("")
    (unit / "icons.json").write_text("{}")
    (unit / "ports" / "event-client.ts").write_text("")
    (unit / "ports" / "icon-source.ts").write_text("")
    (unit / "ports" / "reactive.ts").write_text("")
    (unit / "ports" / "consumer-manifest.ts").write_text("")
    (unit / "adapters" / "event-bus.ts").write_text("")
    (unit / "adapters" / "consumer-runtime.ts").write_text("")
    (unit / "adapters" / "icon-registry.ts").write_text("")
    (unit / "adapters" / "astal.ts").write_text("")
    (install / "ags-platform" / "pinned").write_text("v1.9.2\n")
    # The final all-standalone AGS topology (AD-31/AD-37): every app is its
    # own immutable tag under <install>/apps/<installDir>/<tag>, resolving the
    # ONE shared apps/node_modules/ags-platform shortcut. ags_apps_units owns
    # the spine/XDG links, the optional bin link, the launchers and the
    # always-on starts; the assets corpus owns the autostart file.
    app_fixture = yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "fixtures" / "ags-apps" / "app-list" / "all-standalone.apps.yaml").read_text()
    )
    apps_root = install / "apps"
    (apps_root / "node_modules").mkdir(parents=True, exist_ok=True)
    (apps_root / "node_modules" / "ags-platform").symlink_to(unit)
    for entry in app_fixture["apps"]:
        app_unit = apps_root / entry["installDir"] / entry["tag"]
        app_unit.mkdir(parents=True, exist_ok=True)
        (app_unit / "app.manifest.json").write_text(
            json.dumps(
                {
                    "schemaVersion": 1,
                    "app": entry["app"],
                    "instance": entry["instance"],
                    "configDir": entry["configDir"],
                    "mode": "live",
                    "holdsUnsavedState": False,
                }
            )
            + "\n"
        )
        (app_unit / "app.tsx").write_text(
            f'const appOptions = {{ instanceName: "{entry["instance"]}" }};\n'
        )
        (app_unit / "handler.ts").write_text('export const command = "appearance-refresh";\n')
        if entry["app"] == "bar":
            (app_unit / "icons.json").write_text("{}")
        (apps_root / entry["installDir"] / "pinned").write_text(entry["tag"] + "\n")
        spine = install / "config" / entry["spineLink"]
        spine.symlink_to(app_unit, target_is_directory=True)
        (xdg / entry["xdgLink"]).symlink_to(spine, target_is_directory=True)
        if "binLink" in entry:
            bin_source = app_unit / "bin" / entry["binLink"]
            bin_source.parent.mkdir(parents=True, exist_ok=True)
            bin_source.write_text("#!/bin/sh\nexit 0\n")
            bin_source.chmod(0o755)
            (home / ".local" / "bin" / entry["binLink"]).symlink_to(bin_source)
        if "launcher" in entry:
            launcher = home / ".local" / "bin" / entry["launcher"]
            launcher.write_text("#!/bin/sh\nexec ags-run-locked --expect-instance " + entry["instance"] + "\n")
            launcher.chmod(0o755)
    (install / "config" / "hypr" / "autostart.lua").write_text(
        (Path(__file__).resolve().parents[1] / "fixtures" / "ags-apps" / "autostart" / "v0.12.1.lua").read_text()
    )
    # REQ-023: the two always-on apps are systemd --user units. verify checks
    # the STATIC contract (file, enabled wants link, ExecStop, manifest
    # identity); live unit/PID/bus state is the runtime doctor's job.
    user_units = home / ".config" / "systemd" / "user"
    wants = user_units / "default.target.wants"
    wants.mkdir(parents=True)
    for entry in app_fixture["apps"]:
        if entry["launch"] != "always":
            continue
        unit_name = f"dotfiles-ags-{entry['app']}.service"
        unit_file = user_units / unit_name
        unit_file.write_text(
            "[Unit]\n"
            "PartOf=graphical-session.target\n"
            "After=graphical-session.target\n"
            "\n"
            "[Service]\n"
            "Type=simple\n"
            f"ExecStart={home}/.local/bin/ags-run-locked --exec "
            f"--expect-instance {entry['instance']} -- /usr/bin/ags run -d "
            f"{install}/config/{entry['configDir']}\n"
            f"ExecStop=/usr/bin/ags quit -i {entry['instance']}\n"
            "Restart=on-failure\n"
            "RestartSec=2\n"
            "TimeoutStopSec=10\n"
            "KillMode=mixed\n"
            "\n"
            "[Install]\n"
            "WantedBy=default.target\n"
        )
        (wants / unit_name).symlink_to(unit_file)

    # REQ-071: the GloView activation contract (systemd --user oneshot):
    # unit + enabled wants link + the executable activator/rebuild helper.
    gloview_unit = user_units / "dotfiles-gloview.service"
    gloview_unit.write_text(
        "[Unit]\n"
        "Description=Load the GloView Hyprland plugin and verify its ABI\n"
        "After=dbus.socket graphical-session.target dotfiles-ags-notifications.service\n"
        "\n"
        "[Service]\n"
        "Type=oneshot\n"
        "RemainAfterExit=yes\n"
        f'ExecStart="{home}/.local/bin/gloview-activate"\n'
        "\n"
        "[Install]\n"
        "WantedBy=graphical-session.target\n"
    )
    gloview_wants = user_units / "graphical-session.target.wants"
    gloview_wants.mkdir(parents=True, exist_ok=True)
    (gloview_wants / "dotfiles-gloview.service").symlink_to(gloview_unit)
    for script in ("gloview-activate", "gloview-rebuild"):
        script_path = home / ".local" / "bin" / script
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text("#!/bin/sh\nexit 0\n")
        script_path.chmod(0o755)

    # NOTE: no palette fragments are placed (Epic 4 — the runtime seeder
    # owns the R2 consumer symlink, created above).

    (install / "config" / "nvim" / "init.lua").write_text("")
    (install / "config" / "starship" / "starship.toml").write_text("")
    (install / "config" / "wlogout" / "layout").write_text("")
    # Rendered shell configs (zsh_config + wlogout_config roles): verify checks
    # the FINAL .zshrc / style.css, not the .j2/.tpl sources.
    # gt-3-2: the .zshrc cat line reads the runtime state-root current pointer
    # (criterion 12's grep is tightened to current/colors\.sequences — the
    # orphaned <INSTALL>/generated/palettes/ path would fail the gate).
    (install / "config" / "zsh" / ".zshrc").write_text(
        'command -v starship >/dev/null 2>&1 && eval "$(starship init zsh)"\n'
        '(cat "<STATE>/dotfiles/current/colors.sequences" &)\n'
        '[ -f "${ZDOTDIR:-$HOME/.config/zsh}/.zshrc.local" ] && source "${ZDOTDIR:-$HOME/.config/zsh}/.zshrc.local"\n'
    )
    # Shell-entry seam (zsh_config role — done-criterion 12): the managed
    # ~/.zshenv pointer sets ZDOTDIR at the config-home zsh dir, so zsh finds
    # the spine-rendered .zshrc through the symlink.
    (home / ".zshenv").write_text(f'export ZDOTDIR="{xdg}/zsh"\n')
    (install / "config" / "wlogout" / "style.css").write_text(
        '@import url("<STATE>/dotfiles/current/palette/colors.gtk.css");\n'
        "button { color: @on_surface; }\n"
        '#lock { background-image: image(url("<STATE>/dotfiles/current/icons/lock.svg")); }\n'
        '@import url("appearance.css");\n'
    )
    # Rendered kitty config (kitty_config role): verify checks the FINAL
    # kitty.conf (through the ~/.config/kitty link) for the absolute palette
    # include first, generated appearance.conf second and local.conf last.
    (install / "config" / "kitty" / "kitty.conf").write_text(
        "# managed by provisioning\n"
        f"include {state_home}/dotfiles/current/colors.kitty\n"
        "include appearance.conf\n"
        "include local.conf\n"
        "auto_reload_config -1\n"
    )
    # Rendered btop config (btop_config role): verify pins BOTH non-default
    # settings — the selected theme NAME and save_config_on_exit = false — and
    # the generated theme file, which is a consumer POINTER at current/
    # (stat'ed with follow: true, so a dangling pointer fails).
    (install / "config" / "btop" / "btop.conf").write_text(
        "#? managed by provisioning\n"
        'color_theme = "colors.btop.theme"\n'
        "save_config_on_exit = false\n"
    )
    _btop_theme = "colors.btop.theme"
    (state_cache_palette / _btop_theme).write_text("")

    # Shell-tools clones (zsh_tools role — done-criterion 11): verify checks
    # ~/.oh-my-zsh, ~/.pyenv, ~/.nvm exist as dirs (in the HOME the playbook
    # runs as, which the shell.* block reads from group_vars/all.yml).
    for clone in ("oh-my-zsh", "pyenv", "nvm"):
        (home / f".{clone}").mkdir(parents=True, exist_ok=True)

    # NOTE: no generated/icons render (Epic 4 — the icons provisioning role
    # is deleted; the runtime cache entry above is the single source).

    for name in (
        "hypr",
        "hyprpaper",
        "nvim",
        "starship",
        "wlogout",
        "zsh",
        "kitty",
        "weg",
        "itr",
        "theme-producer",
        "gtk-3.0",
        "gtk-4.0",
        "rofi",
        "btop",
    ):
        (xdg / name).symlink_to(install / "config" / name, target_is_directory=True)

    # GTK skeleton files (gt-3-1 / F-4.2): both spine gtk.css files carry the
    # palette import then the generated appearance import LAST (the fixture IS
    # the provisioned machine and must satisfy the skeleton + ordering gates).
    for name in ("gtk-3.0", "gtk-4.0"):
        (install / "config" / name / "gtk.css").write_text(
            '@import "colors.css";\n'
            '@import "appearance.css";\n'
        )
