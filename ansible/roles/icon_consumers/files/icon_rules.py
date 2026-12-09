#!/usr/bin/env python3
"""Compose and validate the per-consumer icon manifests, and gate corpus projections.

This is the ONE implementation of the consumer-manifest contract used by
provisioning (doc 118 §4, mirrored from ``ags-platform/ports/consumer-manifest``):

* ``compose``          — write ``<install>/icon-consumers/<id>.yaml`` from the
                        installed app tags plus the composition's non-AGS list.
* ``check-consumers``  — re-derive the expected set and re-validate the deployed
                        projection directory read-only.
* ``check-projection`` — assert a deployed ``icons.json`` is exactly the
                        projection of the deployed corpus
                        ``<install>/icon-mappings/icons.yaml``.
* ``check-wlogout``    — assert every ``wlogout`` variant output exists under the
                        rendered ``current/icons`` dir.

Input model
-----------

An AGS consumer authors ONE ``icon-consumer.yaml`` at its app-tag root. The
manifest is version 1 and its accepted shape is:

``version`` (1), ``id`` (kebab-case, equals the app id), ``slots`` (array),
``panels`` (array), optional ``scripts`` (array of ``{id, group, variant}``).
Unknown keys are rejected at every level.

A slot is ``{id, group, surface, state|variant, style?, size?}`` and carries
exactly one of ``state`` (a registered state function) or ``variant`` (a literal
corpus variant). A panel is ``{id, label, trigger: {slot, open}, parent?,
visibleWhen?, elements[]}``. Elements are the standard catalog
(``row``, ``icon``, ``slider``, ``switch``, ``icon-toggle``, ``button``,
``disclosure``, ``section-header``, ``hero``, ``segmented``, ``empty``,
``footer-row``, ``component``); every icon-bearing element carries a ``slot``
reference or an inline ``group``/``surface`` plus exactly one of
``state``/``variant``. Ids are unique across slots, panels and elements.

The composition's ``manifests_dir/icon-consumers.yaml`` is the non-AGS source.
It is a version-1 document with a ``consumers`` list; each entry is a manifest
document with ``id`` and optional ``scripts`` and MUST NOT declare slots or
panels (these consumers are read-only file references, doc 118 §4.4)::

    version: 1
    consumers:
      - id: wlogout
        scripts:
          - {id: wlogout-lock, group: wlogout, variant: lock}

A legacy ``icon-consumers.yaml`` at an app-tag root is ignored with a notice.

Projection
----------

``<install>/icon-consumers/<id>.yaml`` and ``<id>.json`` are the same validated
manifest document in a stable key order (doc 118 §4 fields, then the derived
``groups`` and ``surfaces`` lists). The JSON (indent 2, trailing newline) is what
the live apps parse; the YAML is the human projection. Provisioning recomposes
both from the tags, so a bench-written JSON is reverted on the next provision.
The projection directory is exactly the derived id set; there is no hand list.

The corpus mapping is the authority for groups, surfaces, styles and variants.
The app's ``consumer-registry.json`` is the authority for the names of code
functions (states/values/conditions/actions). A manifest that uses a named
function but ships no registry is a failure naming the app.

Exit status: 0 on success, 1 on a contract violation (the message names the
consumer/id/group/surface or the platform/corpus tag), 2 on usage/IO errors.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

MANIFEST_VERSION = 1

SURFACES = ("wallpaper", "dark-glass", "solid")

#: The standard element catalog (doc 118 §4.2). ``component`` is the bespoke
#: escape hatch: declared for descriptor completeness, never bench-creatable.
ELEMENT_KINDS = (
    "row",
    "icon",
    "slider",
    "switch",
    "icon-toggle",
    "button",
    "disclosure",
    "section-header",
    "hero",
    "segmented",
    "empty",
    "footer-row",
    "component",
)

#: Kinds whose glyph is part of the element, not optional decoration.
ICON_REQUIRED = frozenset({"row", "icon", "slider", "icon-toggle", "footer-row"})

CONSUMER_ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

#: The four code seams an app registers. A manifest names them; the registry
#: (``consumer-registry.json``) is the only source of truth for what exists.
REGISTRY_KEYS = ("states", "values", "conditions", "actions")

TOP_LEVEL_KEYS = ("version", "id", "surface", "slots", "panels", "scripts")
LIST_DOCUMENT_KEYS = ("version", "consumers")
#: The material each place draws on, DERIVED from where it lives (REQ-150).
#: Slots inherit the consumer document's own window material; panel elements
#: draw on glass. Defaults to the bar strip.
DEFAULT_DOCUMENT_SURFACE = "wallpaper"
ELEMENT_SURFACE = "dark-glass"


def _place_surface(value: dict[str, Any], derived: str, where: str) -> str:
    """A place never chooses its material or its drawing (schema_major 3).

    The material follows where the place lives; a declared `surface` is
    accepted only when it equals the derived one. The retired `style` field is
    a named error: the icon's category_styles decide.
    """
    if "style" in value:
        raise RuleError(
            f"{where}: 'style' is retired -- a place never chooses a drawing; "
            "the icon's category_styles decide"
        )
    declared = value.get("surface")
    if declared is None:
        return derived
    if declared not in SURFACES:
        raise RuleError(
            f"{where}: 'surface' is {declared!r}, expected one of {list(SURFACES)}"
        )
    if declared != derived:
        raise RuleError(
            f"{where}: 'surface' is {declared!r} but this place draws on "
            f"{derived!r} -- the material follows where the place lives; "
            "remove the field"
        )
    return derived


SLOT_KEYS = ("id", "group", "surface", "state", "variant", "style", "size", "spot")
PANEL_KEYS = ("id", "label", "trigger", "parent", "visibleWhen", "elements")
TRIGGER_KEYS = ("slot", "open")
SCRIPT_KEYS = ("id", "group", "variant")
SEGMENT_KEYS = ("id", "text")
ICON_KEYS = ("group", "surface", "state", "variant", "style", "size", "slot")

#: Per-kind allowed keys; unknown keys are refused, so this map is complete.
ELEMENT_KEYS: dict[str, tuple[str, ...]] = {
    "row": ("kind", "id", *ICON_KEYS, "text", "value", "condition", "action"),
    "icon": ("kind", "id", *ICON_KEYS, "condition", "action"),
    "slider": (
        "kind",
        "id",
        *ICON_KEYS,
        "text",
        "value",
        "condition",
        "action",
    ),
    "switch": (
        "kind",
        "id",
        *ICON_KEYS,
        "text",
        "value",
        "condition",
        "action",
    ),
    "icon-toggle": (
        "kind",
        "id",
        *ICON_KEYS,
        "text",
        "value",
        "condition",
        "action",
    ),
    "button": ("kind", "id", *ICON_KEYS, "text", "condition", "action"),
    "disclosure": ("kind", "id", "text", "condition", "elements"),
    "section-header": ("kind", "id", "text", "condition"),
    "hero": ("kind", "id", "text", "value", "condition"),
    "segmented": ("kind", "id", "text", "value", "options", "condition", "action"),
    "empty": ("kind", "id", *ICON_KEYS, "text", "condition", "action"),
    "footer-row": ("kind", "id", *ICON_KEYS, "text", "condition", "action"),
    "component": ("kind", "id", "component", "text", "condition", "action"),
}


class RuleError(Exception):
    """A manifest, corpus, registry, or projection violates the contract."""


def _load_yaml(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuleError(f"cannot read {path}: {exc}") from exc
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RuleError(f"cannot parse {path}: {exc}") from exc


def _load_json(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuleError(f"cannot read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuleError(f"cannot parse {path}: {exc}") from exc


def load_corpus(path: Path) -> dict[str, Any]:
    """Load the one corpus group map, refusing anything but a group mapping."""
    document = _load_yaml(path)
    if not isinstance(document, dict) or not document:
        raise RuleError(f"corpus {path} is not a non-empty group map")
    for name, entry in document.items():
        if not isinstance(entry, dict):
            raise RuleError(f"corpus {path}: group {name!r} is not a mapping")
        surface = entry.get("surface")
        if surface not in SURFACES:
            raise RuleError(
                f"corpus {path}: group {name!r} surface {surface!r} is not one "
                f"of {list(SURFACES)}"
            )
    return dict(document)


def group_surfaces(entry: dict[str, Any]) -> list[str]:
    """The surfaces a corpus group serves (`serves` defaults to `[surface]`)."""
    surface = str(entry["surface"])
    serves = entry.get("serves")
    if serves is None:
        return [surface]
    if not isinstance(serves, list) or not serves:
        raise RuleError("group surface contract: 'serves' must be a non-empty list")
    resolved: list[str] = []
    for item in serves:
        if item not in SURFACES:
            raise RuleError(f"group serves unknown surface {item!r}")
        if item not in resolved:
            resolved.append(str(item))
    if surface not in resolved:
        raise RuleError(f"'serves' does not contain the group's own surface {surface!r}")
    return resolved


# ── manifest shape ──────────────────────────────────────────────────────────


def _is_mapping(value: Any) -> bool:
    return isinstance(value, dict)


def _reject_unknown(value: dict[str, Any], allowed: tuple[str, ...], where: str) -> None:
    unknown = [key for key in value if key not in allowed]
    if unknown:
        raise RuleError(
            f"{where}: unknown key(s) {unknown} (allowed: {', '.join(allowed)})"
        )


def _non_empty_string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RuleError(f"{where} must be a non-empty string, got {value!r}")
    return value


def _optional_string(value: Any, where: str) -> str | None:
    if value is None:
        return None
    return _non_empty_string(value, where)


def _optional_size(value: Any, where: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise RuleError(f"{where} must be a positive integer, got {value!r}")
    return value


def _register_id(seen: set[str], value: str, where: str) -> None:
    if value in seen:
        raise RuleError(f"{where}: id {value!r} is declared more than once")
    seen.add(value)


def _validate_icon_binding(
    value: dict[str, Any], where: str, *, required: bool
) -> None:
    has_inline = any(key in value for key in ICON_KEYS if key != "slot")
    slot = value.get("slot")
    if slot is not None:
        if has_inline:
            raise RuleError(
                f"{where}: an icon is either a 'slot' reference or an inline "
                "group/surface binding, never both"
            )
        _non_empty_string(slot, f"{where} \"slot\"")
        return
    if not has_inline:
        if required:
            raise RuleError(
                f"{where}: this element needs an icon: 'slot', or "
                "'group'/'surface' plus exactly one of 'state'/'variant'"
            )
        return
    _non_empty_string(value.get("group"), f"{where} \"group\"")
    _place_surface(value, ELEMENT_SURFACE, where)
    state = value.get("state")
    variant = value.get("variant")
    if (state is None) == (variant is None):
        raise RuleError(
            f"{where}: an icon binding carries exactly one of 'state' or 'variant'"
        )
    if state is not None:
        _non_empty_string(state, f"{where} \"state\"")
    if variant is not None:
        _non_empty_string(variant, f"{where} \"variant\"")
    _optional_size(value.get("size"), f"{where} \"size\"")


def _validate_segment_options(value: Any, where: str) -> None:
    if not isinstance(value, list) or not value:
        raise RuleError(f"{where}: 'options' must be a non-empty array")
    ids: set[str] = set()
    for index, option in enumerate(value):
        at = f"{where} option {index}"
        if not _is_mapping(option):
            raise RuleError(f"{at} must be a mapping")
        _reject_unknown(option, SEGMENT_KEYS, at)
        option_id = _non_empty_string(option.get("id"), f"{at} \"id\"")
        _register_id(ids, option_id, at)
        _non_empty_string(option.get("text"), f"{at} \"text\"")


def _validate_element(
    value: Any, where: str, ids: set[str], element_ids: set[str]
) -> None:
    if not _is_mapping(value):
        raise RuleError(f"{where} must be a mapping")
    kind = value.get("kind")
    if kind not in ELEMENT_KINDS:
        raise RuleError(
            f"{where}: element kind {kind!r} is not one of {list(ELEMENT_KINDS)}"
        )
    _reject_unknown(value, ELEMENT_KEYS[str(kind)], where)
    element_id = _non_empty_string(value.get("id"), f"{where} \"id\"")
    _register_id(ids, element_id, where)
    element_ids.add(element_id)

    if kind == "disclosure":
        _optional_string(value.get("text"), f"{where} \"text\"")
        _optional_string(value.get("condition"), f"{where} \"condition\"")
        nested = value.get("elements")
        if not isinstance(nested, list) or not nested:
            raise RuleError(f"{where}: a disclosure 'elements' must be a non-empty array")
        for index, child in enumerate(nested):
            _validate_element(child, f"{where} element {index}", ids, element_ids)
        return

    if kind == "section-header":
        _non_empty_string(value.get("text"), f"{where} \"text\"")
        _optional_string(value.get("condition"), f"{where} \"condition\"")
        return

    if kind == "hero":
        _non_empty_string(value.get("value"), f"{where} \"value\"")
        _optional_string(value.get("text"), f"{where} \"text\"")
        _optional_string(value.get("condition"), f"{where} \"condition\"")
        return

    if kind == "segmented":
        _non_empty_string(value.get("value"), f"{where} \"value\"")
        _validate_segment_options(value.get("options"), where)
        _optional_string(value.get("text"), f"{where} \"text\"")
        _optional_string(value.get("condition"), f"{where} \"condition\"")
        _optional_string(value.get("action"), f"{where} \"action\"")
        return

    if kind == "component":
        _non_empty_string(value.get("component"), f"{where} \"component\"")
        _optional_string(value.get("text"), f"{where} \"text\"")
        _optional_string(value.get("condition"), f"{where} \"condition\"")
        _optional_string(value.get("action"), f"{where} \"action\"")
        return

    _validate_icon_binding(
        value, where, required=str(kind) in ICON_REQUIRED
    )
    _optional_string(value.get("text"), f"{where} \"text\"")
    _optional_string(value.get("condition"), f"{where} \"condition\"")
    _optional_string(value.get("action"), f"{where} \"action\"")
    if kind in ("slider", "switch", "icon-toggle"):
        _non_empty_string(value.get("value"), f"{where} \"value\"")
    elif kind == "row":
        _optional_string(value.get("value"), f"{where} \"value\"")


def _validate_slot(
    value: Any,
    where: str,
    ids: set[str],
    slot_ids: set[str],
    document_surface: str,
) -> None:
    if not _is_mapping(value):
        raise RuleError(f"{where} must be a mapping")
    _reject_unknown(value, SLOT_KEYS, where)
    slot_id = _non_empty_string(value.get("id"), f"{where} \"id\"")
    where = f"{where} (slot {slot_id!r})"
    _register_id(ids, slot_id, where)
    slot_ids.add(slot_id)
    _non_empty_string(value.get("group"), f"{where} \"group\"")
    _place_surface(value, document_surface, where)
    state = value.get("state")
    variant = value.get("variant")
    if (state is None) == (variant is None):
        raise RuleError(
            f"{where}: a slot carries exactly one of 'state' (a registered "
            "state function) or 'variant' (a literal variant)"
        )
    if state is not None:
        _non_empty_string(state, f"{where} \"state\"")
    if variant is not None:
        _non_empty_string(variant, f"{where} \"variant\"")
    _optional_size(value.get("size"), f"{where} \"size\"")
    # Slots sharing a `spot` are modes of one visual place; the UI groups them.
    _optional_string(value.get("spot"), f"{where} \"spot\"")


def _validate_trigger(value: Any, where: str) -> str:
    if not _is_mapping(value):
        raise RuleError(f"{where} must be a mapping")
    _reject_unknown(value, TRIGGER_KEYS, where)
    _non_empty_string(value.get("open"), f"{where} \"open\"")
    return _non_empty_string(value.get("slot"), f"{where} \"slot\"")


def _validate_panel(
    value: Any,
    where: str,
    ids: set[str],
    panel_ids: set[str],
    element_ids: set[str],
) -> tuple[str, str | None, str]:
    if not _is_mapping(value):
        raise RuleError(f"{where} must be a mapping")
    _reject_unknown(value, PANEL_KEYS, where)
    panel_id = _non_empty_string(value.get("id"), f"{where} \"id\"")
    _register_id(ids, panel_id, where)
    panel_ids.add(panel_id)
    _non_empty_string(value.get("label"), f"{where} \"label\"")
    trigger_slot = _validate_trigger(value.get("trigger"), f"{where} \"trigger\"")
    parent = _optional_string(value.get("parent"), f"{where} \"parent\"")
    _optional_string(value.get("visibleWhen"), f"{where} \"visibleWhen\"")
    elements = value.get("elements")
    if not isinstance(elements, list):
        raise RuleError(f"{where}: 'elements' must be an array")
    for index, element in enumerate(elements):
        _validate_element(element, f"{where} element {index}", ids, element_ids)
    return panel_id, parent, trigger_slot


def _validate_script(value: Any, where: str, ids: set[str]) -> None:
    if not _is_mapping(value):
        raise RuleError(f"{where} must be a mapping")
    _reject_unknown(value, SCRIPT_KEYS, where)
    script_id = _non_empty_string(value.get("id"), f"{where} \"id\"")
    _register_id(ids, script_id, where)
    _non_empty_string(value.get("group"), f"{where} \"group\"")
    _non_empty_string(value.get("variant"), f"{where} \"variant\"")


def read_manifest(raw: Any, *, where: str) -> dict[str, Any]:
    """Validate one consumer manifest and return a copy of the authored mapping."""
    if not _is_mapping(raw):
        raise RuleError(f"{where} must be a mapping")
    _reject_unknown(raw, TOP_LEVEL_KEYS, where)
    if raw.get("version") != MANIFEST_VERSION:
        raise RuleError(
            f"{where} version {raw.get('version')!r} is not supported "
            f"(expected {MANIFEST_VERSION})"
        )
    consumer_id = raw.get("id")
    if not isinstance(consumer_id, str) or not CONSUMER_ID_RE.match(consumer_id):
        raise RuleError(f"{where} id {consumer_id!r} is not a kebab-case slug")

    if not isinstance(raw.get("slots"), list):
        raise RuleError(f"consumer {consumer_id!r}: 'slots' must be an array")
    if not isinstance(raw.get("panels"), list):
        raise RuleError(f"consumer {consumer_id!r}: 'panels' must be an array")

    document_surface = raw.get("surface", DEFAULT_DOCUMENT_SURFACE)
    if document_surface not in SURFACES:
        raise RuleError(
            f"consumer {consumer_id!r}: 'surface' is {document_surface!r}, "
            f"expected one of {list(SURFACES)}"
        )

    ids: set[str] = set()
    slot_ids: set[str] = set()
    panel_ids: set[str] = set()
    element_ids: set[str] = set()

    for index, slot in enumerate(raw["slots"]):
        _validate_slot(
            slot,
            f"consumer {consumer_id!r}: slot {index}",
            ids,
            slot_ids,
            str(document_surface),
        )

    panels: list[tuple[str, str | None, str]] = []
    for index, panel in enumerate(raw["panels"]):
        panels.append(
            _validate_panel(
                panel,
                f"consumer {consumer_id!r}: panel {index}",
                ids,
                panel_ids,
                element_ids,
            )
        )

    for panel_id, _parent, trigger_slot in panels:
        if trigger_slot not in slot_ids and trigger_slot not in element_ids:
            raise RuleError(
                f"consumer {consumer_id!r}: panel {panel_id!r} trigger names "
                f"{trigger_slot!r}, which is neither a declared slot nor a "
                "panel element"
            )

    for panel_id, parent, _trigger in panels:
        if parent is None:
            continue
        if parent not in panel_ids:
            raise RuleError(
                f"consumer {consumer_id!r}: panel {panel_id!r} parent {parent!r} "
                "is not a declared panel"
            )
        if parent == panel_id:
            raise RuleError(
                f"consumer {consumer_id!r}: panel {panel_id!r} cannot be its own parent"
            )
    parents = {panel_id: parent for panel_id, parent, _ in panels}
    for panel_id, _parent, _trigger in panels:
        chain: set[str] = set()
        cursor: str | None = panel_id
        while cursor is not None and parents.get(cursor) is not None:
            if cursor in chain:
                raise RuleError(
                    f"consumer {consumer_id!r}: panel parent chain starting at "
                    f"{panel_id!r} is cyclic"
                )
            chain.add(cursor)
            cursor = parents[cursor]

    scripts = raw.get("scripts")
    if scripts is not None:
        if not isinstance(scripts, list):
            raise RuleError(
                f"consumer {consumer_id!r}: 'scripts' must be an array of "
                "script declarations"
            )
        for index, script in enumerate(scripts):
            _validate_script(
                script, f"consumer {consumer_id!r}: script {index}", ids
            )

    return copy.deepcopy(raw)


# ── registry shape ──────────────────────────────────────────────────────────


def read_registry(path: Path) -> dict[str, list[str]]:
    """Validate ``consumer-registry.json`` and return its four name buckets."""
    raw = _load_json(path)
    if not _is_mapping(raw):
        raise RuleError(
            f"{path} must be a mapping with states/values/conditions/actions"
        )
    _reject_unknown(raw, REGISTRY_KEYS, str(path))
    registry: dict[str, list[str]] = {}
    for key in REGISTRY_KEYS:
        names = raw.get(key)
        if not isinstance(names, list):
            raise RuleError(f"{path}: '{key}' must be an array of names")
        seen: set[str] = set()
        for name in names:
            _non_empty_string(name, f"{path}: '{key}' entry")
            if name in seen:
                raise RuleError(f"{path}: '{key}' lists {name!r} twice")
            seen.add(name)
        registry[key] = [str(name) for name in names]
    return registry


# ── corpus + code seam ──────────────────────────────────────────────────────


def _element_bindings(elements: list[Any]):
    for element in elements:
        if not _is_mapping(element):
            continue
        if element.get("kind") == "disclosure":
            nested = element.get("elements")
            if isinstance(nested, list):
                yield from _element_bindings(nested)
            continue
        if element.get("slot") is not None:
            continue
        if "group" in element:
            yield element


def derived_references(manifest: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The sorted unique groups and surfaces a manifest references."""
    groups: set[str] = set()
    surfaces: set[str] = set()
    document_surface = str(manifest.get("surface", DEFAULT_DOCUMENT_SURFACE))
    for slot in manifest.get("slots") or []:
        if isinstance(slot, dict):
            groups.add(str(slot["group"]))
            surfaces.add(document_surface)
    for panel in manifest.get("panels") or []:
        if not isinstance(panel, dict):
            continue
        elements = panel.get("elements")
        if not isinstance(elements, list):
            continue
        for element in _element_bindings(elements):
            groups.add(str(element["group"]))
            surfaces.add(ELEMENT_SURFACE)
    for script in manifest.get("scripts") or []:
        if isinstance(script, dict):
            groups.add(str(script["group"]))
    return sorted(groups), sorted(surfaces)


def _corpus_check_binding(
    entry: dict[str, Any] | None,
    *,
    consumer_id: str,
    where: str,
    group: str,
    surface: str,
    style: str | None,
    variant: str | None,
) -> None:
    if entry is None:
        raise RuleError(
            f"consumer {consumer_id!r}: {where} names group {group!r}, which is "
            "not in the corpus"
        )
    served = group_surfaces(entry)
    if surface not in served:
        raise RuleError(
            f"consumer {consumer_id!r}: {where} binds group {group!r} on surface "
            f"{surface!r}, but the group serves {served}"
        )
    if style is not None:
        styles = entry.get("styles")
        declared = styles if isinstance(styles, list) else []
        if style not in declared:
            raise RuleError(
                f"consumer {consumer_id!r}: {where} names style {style!r}, which "
                f"group {group!r} does not declare (declared: {declared})"
            )
    if variant is not None:
        variants = [
            item.get("name")
            for item in entry.get("variants") or []
            if isinstance(item, dict)
        ]
        if variant not in variants:
            raise RuleError(
                f"consumer {consumer_id!r}: {where} names variant {variant!r}, "
                f"which group {group!r} does not draw (variants: {variants})"
            )


def lint_corpus(manifest: dict[str, Any], corpus: dict[str, Any]) -> None:
    """Every slot/script/icon reference must exist, serve the surface, resolve."""
    consumer_id = str(manifest["id"])
    document_surface = str(manifest.get("surface", DEFAULT_DOCUMENT_SURFACE))
    for slot in manifest.get("slots") or []:
        if not isinstance(slot, dict):
            continue
        _corpus_check_binding(
            corpus.get(str(slot["group"])),
            consumer_id=consumer_id,
            where=f"slot {slot['id']!r}",
            group=str(slot["group"]),
            surface=document_surface,
            style=None,
            variant=slot.get("variant"),
        )
    for panel in manifest.get("panels") or []:
        if not isinstance(panel, dict):
            continue
        elements = panel.get("elements")
        if not isinstance(elements, list):
            continue
        for element in _element_bindings(elements):
            _corpus_check_binding(
                corpus.get(str(element["group"])),
                consumer_id=consumer_id,
                where=f"panel {panel['id']!r} element {element['id']!r}",
                group=str(element["group"]),
                surface=ELEMENT_SURFACE,
                style=None,
                variant=element.get("variant"),
            )
    for script in manifest.get("scripts") or []:
        if not isinstance(script, dict):
            continue
        entry = corpus.get(str(script["group"]))
        if entry is None:
            raise RuleError(
                f"consumer {consumer_id!r}: script {script['id']!r} names group "
                f"{script['group']!r}, which is not in the corpus"
            )
        variants = [
            item.get("name")
            for item in entry.get("variants") or []
            if isinstance(item, dict)
        ]
        if script.get("variant") not in variants:
            raise RuleError(
                f"consumer {consumer_id!r}: script {script['id']!r} names variant "
                f"{script['variant']!r}, which group {script['group']!r} does not "
                f"draw (variants: {variants})"
            )


def _element_code_names(element: dict[str, Any]):
    kind = element.get("kind")
    if kind in ("slider", "switch", "icon-toggle"):
        yield "values", element.get("value"), "value"
    elif kind == "row":
        yield "values", element.get("value"), "value"
    elif kind == "hero":
        yield "values", element.get("value"), "value"
    elif kind == "segmented":
        yield "values", element.get("value"), "value"
    if kind != "component":
        yield "states", element.get("state"), "state"
    yield "conditions", element.get("condition"), "condition"
    yield "actions", element.get("action"), "action"


def _walk_code_names(elements: list[Any]):
    for element in elements:
        if not isinstance(element, dict):
            continue
        if element.get("kind") == "disclosure":
            yield "conditions", element.get("condition"), "condition"
            nested = element.get("elements")
            if isinstance(nested, list):
                yield from _walk_code_names(nested)
            continue
        yield from _element_code_names(element)


def code_names(manifest: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Every registered code name the manifest uses: (bucket, name, where)."""
    consumer_id = str(manifest["id"])
    found: list[tuple[str, str, str]] = []
    for slot in manifest.get("slots") or []:
        if isinstance(slot, dict) and slot.get("state") is not None:
            found.append(
                ("states", str(slot["state"]), f"consumer {consumer_id!r}: slot {slot['id']!r}")
            )
    for panel in manifest.get("panels") or []:
        if not isinstance(panel, dict):
            continue
        where = f"consumer {consumer_id!r}: panel {panel['id']!r}"
        trigger = panel.get("trigger")
        if isinstance(trigger, dict) and trigger.get("open") is not None:
            found.append(("states", str(trigger["open"]), f"{where} trigger"))
        if panel.get("visibleWhen") is not None:
            found.append(
                ("conditions", str(panel["visibleWhen"]), where)
            )
        elements = panel.get("elements")
        if isinstance(elements, list):
            for bucket, name, label in _walk_code_names(elements):
                if name is not None:
                    found.append((bucket, str(name), f"{where} {label}"))
    return found


def lint_registry(
    manifest: dict[str, Any],
    registry: dict[str, list[str]] | None,
    registry_path: Path,
) -> None:
    """Every named code function must exist in the app's registry (doc 118 §4.3)."""
    consumer_id = str(manifest["id"])
    names = code_names(manifest)
    if registry is None:
        if names:
            buckets: dict[str, list[str]] = {}
            for bucket, name, _where in names:
                buckets.setdefault(bucket, []).append(name)
            summary = ", ".join(
                f"{bucket}={sorted(set(values))}" for bucket, values in buckets.items()
            )
            raise RuleError(
                f"consumer {consumer_id!r} uses named code functions ({summary}) "
                f"but no consumer-registry.json was found at {registry_path}"
            )
        return
    declared = {bucket: set(registry.get(bucket) or []) for bucket in REGISTRY_KEYS}
    for bucket, name, where in names:
        if name not in declared[bucket]:
            singular = bucket[:-1]
            raise RuleError(
                f"{where} names {singular} {name!r}, which "
                f"{registry_path} does not declare"
            )


# ── sources ─────────────────────────────────────────────────────────────────


def _app_units(apps_file: Path) -> list[tuple[str, str, str, Path]]:
    document = _load_yaml(apps_file)
    if not isinstance(document, dict) or not isinstance(document.get("apps"), list):
        raise RuleError(f"{apps_file} must be a mapping with an apps list")
    units: list[tuple[str, str, str, Path]] = []
    for entry in document["apps"]:
        if not isinstance(entry, dict):
            raise RuleError(f"{apps_file}: every app entry must be a mapping")
        app_id = entry.get("app")
        install_dir_name = entry.get("installDir")
        tag = entry.get("tag")
        if not all(
            isinstance(value, str) and value
            for value in (app_id, install_dir_name, tag)
        ):
            raise RuleError(
                f"{apps_file}: app entry {entry!r} must carry app/installDir/tag"
            )
        units.append((str(app_id), str(install_dir_name), str(tag), entry))
    return units


def load_app_manifests(
    install_dir: Path, apps_file: Path
) -> tuple[list[tuple[str, Any, dict[str, list[str]] | None, Path]], list[str]]:
    """Read every installed app's singular manifest + optional registry."""
    found: list[tuple[str, Any, dict[str, list[str]] | None, Path]] = []
    notices: list[str] = []
    for app_id, install_dir_name, tag, _entry in _app_units(apps_file):
        unit = install_dir / "apps" / install_dir_name / tag
        manifest_path = unit / "icon-consumer.yaml"
        legacy_path = unit / "icon-consumers.yaml"
        if legacy_path.is_file():
            notices.append(
                f"app {app_id!r} tag {tag!r} ships the retired "
                f"{legacy_path.name} at {legacy_path}; ignored (migrate to "
                "icon-consumer.yaml)"
            )
        if not manifest_path.is_file():
            continue
        raw = _load_yaml(manifest_path)
        if isinstance(raw, dict) and raw.get("id") is not None:
            if raw.get("id") != app_id:
                raise RuleError(
                    f"{manifest_path}: manifest id {raw.get('id')!r} does not "
                    f"equal the app id {app_id!r} (tag {tag!r})"
                )
        registry_path = unit / "consumer-registry.json"
        registry = read_registry(registry_path) if registry_path.is_file() else None
        found.append(
            (f"app {app_id!r} tag {tag!r} ({manifest_path})", raw, registry, registry_path)
        )
    return found, notices


def load_composition_manifests(
    list_file: Path,
) -> list[tuple[str, Any, dict[str, list[str]] | None, Path]]:
    """Read the non-AGS manifest list (script-only consumers such as wlogout)."""
    if not list_file.is_file():
        raise RuleError(
            f"composition icon-consumer list {list_file} is missing; declare every "
            "non-AGS consumer there"
        )
    document = _load_yaml(list_file)
    if not isinstance(document, dict):
        raise RuleError(f"{list_file} must be a mapping")
    _reject_unknown(document, LIST_DOCUMENT_KEYS, str(list_file))
    if document.get("version") != MANIFEST_VERSION:
        raise RuleError(
            f"{list_file} version {document.get('version')!r} is not supported "
            f"(expected {MANIFEST_VERSION})"
        )
    consumers = document.get("consumers")
    if not isinstance(consumers, list):
        raise RuleError(f"{list_file} 'consumers' must be an array")
    found: list[tuple[str, Any, dict[str, list[str]] | None, Path]] = []
    for index, entry in enumerate(consumers):
        where = f"{list_file} consumers[{index}]"
        if not isinstance(entry, dict):
            raise RuleError(f"{where} must be a mapping")
        for key in ("slots", "panels"):
            if entry.get(key):
                raise RuleError(
                    f"{where} declares '{key}'; a non-AGS consumer is a "
                    "script-only manifest document (no slots/panels)"
                )
        normalized = dict(entry)
        normalized.setdefault("version", MANIFEST_VERSION)
        normalized["slots"] = list(entry.get("slots") or [])
        normalized["panels"] = list(entry.get("panels") or [])
        found.append((where, normalized, None, list_file))
    return found


def discover_manifests(
    install_dir: Path, apps_file: Path, list_file: Path
) -> tuple[list[tuple[str, Any, dict[str, list[str]] | None, Path]], list[str]]:
    apps, notices = load_app_manifests(install_dir, apps_file)
    return apps + load_composition_manifests(list_file), notices


def expected_manifests(
    install_dir: Path,
    apps_file: Path,
    list_file: Path,
    corpus: dict[str, Any],
) -> tuple[dict[str, tuple[str, dict[str, Any], dict[str, list[str]] | None, Path]], list[str]]:
    """Validate every source manifest and key it by unique consumer id."""
    sources, notices = discover_manifests(install_dir, apps_file, list_file)
    expected: dict[
        str, tuple[str, dict[str, Any], dict[str, list[str]] | None, Path]
    ] = {}
    for source, raw, registry, registry_path in sources:
        manifest = read_manifest(raw, where=source)
        consumer_id = str(manifest["id"])
        if consumer_id in expected:
            first_source = expected[consumer_id][0]
            raise RuleError(
                f"consumer id {consumer_id!r} is declared twice: "
                f"{first_source} and {source}"
            )
        lint_corpus(manifest, corpus)
        lint_registry(manifest, registry, registry_path)
        expected[consumer_id] = (source, manifest, registry, registry_path)
    return expected, notices


def projection_document(manifest: dict[str, Any]) -> dict[str, Any]:
    """The authored manifest plus derived groups/surfaces, in a stable order.

    Both projections (``<id>.yaml`` for humans and ``<id>.json`` for the apps)
    serialise this one mapping, so they cannot disagree. The order is fixed
    (doc 118 §4 manifest fields, then the derived lists) so a recompose is
    byte-stable and a bench-written file is overwritten deterministically.
    """
    document = copy.deepcopy(manifest)
    groups, surfaces = derived_references(document)
    document["groups"] = groups
    document["surfaces"] = surfaces
    ordered: dict[str, Any] = {}
    for key in (
        "version",
        "id",
        "surface",
        "slots",
        "panels",
        "scripts",
        "groups",
        "surfaces",
    ):
        if key in document:
            ordered[key] = document[key]
    return ordered


def _projection_text(path: Path, document: dict[str, Any]) -> str:
    """The projection serialisation: YAML for humans, JSON for the apps."""
    if path.suffix == ".json":
        return (
            json.dumps(
                document,
                indent=2,
                sort_keys=False,
                ensure_ascii=False,
            )
            + "\n"
        )
    return yaml.safe_dump(document, sort_keys=False, allow_unicode=True)


def _write_projection(path: Path, document: dict[str, Any]) -> bool:
    content = _projection_text(path, document)
    try:
        if path.read_text(encoding="utf-8") == content:
            return False
    except OSError:
        pass
    path.write_text(content, encoding="utf-8")
    return True


def compose(
    install_dir: Path,
    apps_file: Path,
    list_file: Path,
    output_dir: Path,
    corpus_file: Path,
) -> tuple[list[str], int, list[str]]:
    """Write one projected manifest (YAML + JSON) per consumer; prune stale files."""
    corpus = load_corpus(corpus_file)
    expected, notices = expected_manifests(
        install_dir, apps_file, list_file, corpus
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    updated = 0
    for consumer_id, (_source, manifest, _registry, _path) in expected.items():
        document = projection_document(manifest)
        updated += int(
            _write_projection(output_dir / f"{consumer_id}.yaml", document)
        )
        updated += int(
            _write_projection(output_dir / f"{consumer_id}.json", document)
        )
    for pattern in ("*.yaml", "*.json"):
        for stale in output_dir.glob(pattern):
            if stale.stem not in expected:
                stale.unlink()
                updated += 1
    return sorted(expected), updated, notices


def check_consumers(
    install_dir: Path,
    apps_file: Path,
    list_file: Path,
    output_dir: Path,
    corpus_file: Path,
) -> tuple[list[str], list[str]]:
    """Assert the deployed directory is exactly the expected, valid projection."""
    corpus = load_corpus(corpus_file)
    expected, notices = expected_manifests(
        install_dir, apps_file, list_file, corpus
    )
    if not output_dir.is_dir():
        raise RuleError(
            f"composed icon-consumer directory {output_dir} is missing; run the "
            "icon-consumers role"
        )
    expected_names = {
        f"{consumer_id}.{suffix}"
        for consumer_id in expected
        for suffix in ("yaml", "json")
    }
    actual_names = {
        path.name
        for pattern in ("*.yaml", "*.json")
        for path in output_dir.glob(pattern)
    }
    if actual_names != expected_names:
        missing = sorted(expected_names - actual_names)
        unexpected = sorted(actual_names - expected_names)
        raise RuleError(
            "composed icon-consumer projection is stale: "
            f"missing={missing}, unexpected={unexpected} "
            f"(expected ids={sorted(expected)}, each with .yaml + .json)"
        )
    for consumer_id, (source, manifest, registry, registry_path) in expected.items():
        path = output_dir / f"{consumer_id}.yaml"
        raw = _load_yaml(path)
        if not isinstance(raw, dict):
            raise RuleError(f"composed {path} is not a mapping")
        json_path = output_dir / f"{consumer_id}.json"
        json_raw = _load_json(json_path)
        if not isinstance(json_raw, dict):
            raise RuleError(f"composed {json_path} is not a mapping")
        if json_raw != raw:
            raise RuleError(
                f"composed {json_path} does not match {path} (consumer "
                f"{consumer_id!r}); the app manifest and the human projection "
                "must be the same document. Re-run the icon-consumers role."
            )
        derived_groups = raw.get("groups")
        derived_surfaces = raw.get("surfaces")
        stripped = {
            key: value for key, value in raw.items() if key not in ("groups", "surfaces")
        }
        deployed = read_manifest(stripped, where=f"composed {path}")
        if deployed != manifest:
            raise RuleError(
                f"composed {path} does not match the manifest at {source} "
                f"(consumer {consumer_id!r}); re-run the icon-consumers role"
            )
        groups, surfaces = derived_references(deployed)
        if derived_groups != groups or derived_surfaces != surfaces:
            raise RuleError(
                f"composed {path} has stale derived references "
                f"(groups={derived_groups!r}, surfaces={derived_surfaces!r}); "
                f"expected groups={groups!r}, surfaces={surfaces!r}"
            )
        lint_corpus(deployed, corpus)
        lint_registry(deployed, registry, registry_path)
    return sorted(expected), notices


# ── corpus / rendered projections ───────────────────────────────────────────


def _projection_bytes(corpus: dict[str, Any]) -> bytes:
    """The runtime's `icons.json` wire format: indent=2, sorted, trailing NL."""
    manifest = {"schemaVersion": 3}
    manifest.update(corpus)
    return (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")


def check_projection(
    corpus_file: Path,
    platform_manifest: Path,
    platform_tag: str,
    corpus_tag: str,
    current_icons_dir: Path | None = None,
) -> None:
    """Assert the deployed platform (and live icons layer) equals the corpus projection."""
    corpus = load_corpus(corpus_file)
    expected = _projection_bytes(corpus)
    try:
        actual = platform_manifest.read_bytes()
    except OSError as exc:
        raise RuleError(
            f"cannot read the deployed platform icons.json {platform_manifest} "
            f"(ags-platform {platform_tag}, dotfiles-assets {corpus_tag}): {exc}"
        ) from exc
    if actual != expected:
        raise RuleError(
            f"{platform_manifest} is not the projection of {corpus_file}: "
            f"ags-platform {platform_tag} does not match dotfiles-assets "
            f"{corpus_tag} (groups + schemaVersion 2, json indent=2 sort_keys, "
            "trailing newline). Re-release the platform manifest at the corpus "
            "tag or re-pin the corpus."
        )
    if current_icons_dir is not None and current_icons_dir.is_dir():
        current_manifest = current_icons_dir / "icons.json"
        try:
            current = current_manifest.read_bytes()
        except OSError as exc:
            raise RuleError(
                f"the icons layer {current_icons_dir} exists but its icons.json "
                f"is unreadable ({current_manifest}) for dotfiles-assets "
                f"{corpus_tag}: {exc}"
            ) from exc
        if current != expected:
            raise RuleError(
                f"{current_manifest} is not the projection of {corpus_file} "
                f"(dotfiles-assets {corpus_tag}); the rendered icons layer is "
                "stale. Re-render with `dotfiles-runtime wallpaper set`."
            )


def check_wlogout(corpus_file: Path, icons_dir: Path, corpus_tag: str) -> int:
    """Assert every wlogout group variant output exists in the rendered layer."""
    corpus = load_corpus(corpus_file)
    entry = corpus.get("wlogout")
    if not isinstance(entry, dict):
        raise RuleError(
            f"the corpus (dotfiles-assets {corpus_tag}) has no 'wlogout' group"
        )
    served = group_surfaces(entry)
    if len(served) != 1:
        raise RuleError(
            f"the 'wlogout' group must be single-surface for bare artifact names; "
            f"it serves {served} (dotfiles-assets {corpus_tag})"
        )
    variants = entry.get("variants")
    if not isinstance(variants, list) or not variants:
        raise RuleError(
            f"the 'wlogout' group has no variants (dotfiles-assets {corpus_tag})"
        )
    missing: list[str] = []
    for variant in variants:
        if not isinstance(variant, dict) or not variant.get("output"):
            raise RuleError(
                f"the 'wlogout' group variant {variant!r} has no output "
                f"(dotfiles-assets {corpus_tag})"
            )
        path = icons_dir / str(variant["output"])
        if not path.is_file():
            missing.append(str(path))
    if missing:
        raise RuleError(
            "the wlogout stylesheet names rendered artifacts that are missing "
            f"from {icons_dir} (dotfiles-assets {corpus_tag}): {missing}"
        )
    return len(variants)


# ── CLI ─────────────────────────────────────────────────────────────────────


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    compose_parser = sub.add_parser("compose")
    compose_parser.add_argument("--install-dir", type=Path, required=True)
    compose_parser.add_argument("--apps-file", type=Path, required=True)
    compose_parser.add_argument("--list-file", type=Path, required=True)
    compose_parser.add_argument("--output-dir", type=Path, required=True)
    compose_parser.add_argument("--corpus-file", type=Path, required=True)

    check_parser = sub.add_parser("check-consumers")
    check_parser.add_argument("--install-dir", type=Path, required=True)
    check_parser.add_argument("--apps-file", type=Path, required=True)
    check_parser.add_argument("--list-file", type=Path, required=True)
    check_parser.add_argument("--output-dir", type=Path, required=True)
    check_parser.add_argument("--corpus-file", type=Path, required=True)

    projection_parser = sub.add_parser("check-projection")
    projection_parser.add_argument("--corpus-file", type=Path, required=True)
    projection_parser.add_argument("--platform-manifest", type=Path, required=True)
    projection_parser.add_argument("--platform-tag", required=True)
    projection_parser.add_argument("--corpus-tag", required=True)
    projection_parser.add_argument("--current-icons-dir", type=Path)

    wlogout_parser = sub.add_parser("check-wlogout")
    wlogout_parser.add_argument("--corpus-file", type=Path, required=True)
    wlogout_parser.add_argument("--icons-dir", type=Path, required=True)
    wlogout_parser.add_argument("--corpus-tag", required=True)

    return parser


def _print_notices(notices: list[str]) -> None:
    for notice in notices:
        print(f"icon-consumers: notice: {notice}")


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "compose":
            ids, updated, notices = compose(
                args.install_dir,
                args.apps_file,
                args.list_file,
                args.output_dir,
                args.corpus_file,
            )
            _print_notices(notices)
            print(
                f"icon-consumers: composed {len(ids)} consumer manifest(s), "
                f"updated={updated}: {', '.join(ids)}"
            )
        elif args.command == "check-consumers":
            ids, notices = check_consumers(
                args.install_dir,
                args.apps_file,
                args.list_file,
                args.output_dir,
                args.corpus_file,
            )
            _print_notices(notices)
            print(f"icon-consumers: PASS {len(ids)} consumer manifest(s): {', '.join(ids)}")
        elif args.command == "check-projection":
            check_projection(
                args.corpus_file,
                args.platform_manifest,
                args.platform_tag,
                args.corpus_tag,
                args.current_icons_dir,
            )
            print(
                "icons.json projection: PASS "
                f"(ags-platform {args.platform_tag}, dotfiles-assets {args.corpus_tag})"
            )
        elif args.command == "check-wlogout":
            count = check_wlogout(args.corpus_file, args.icons_dir, args.corpus_tag)
            print(
                f"wlogout rendered artifacts: PASS ({count} output(s), "
                f"dotfiles-assets {args.corpus_tag})"
            )
        else:  # pragma: no cover - argparse enforces the choices
            raise RuleError(f"unknown command {args.command!r}")
    except RuleError as exc:
        print(f"icon-rules: FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
