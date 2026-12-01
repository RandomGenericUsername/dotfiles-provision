#!/usr/bin/env python3
"""Compose and validate icon-consumer declarations, and check corpus projections.

This is the ONE implementation of the tool-side `icon-consumers` contract
(`ags-platform/ports/icon-consumers.ts`, version 1) used by provisioning:

* ``compose``                    — write ``<install>/icon-consumers/<id>.yaml``
                                   from the installed app tags plus the
                                   composition's own list document.
* ``check-consumers``            — re-derive the expected set/documents and
                                   validate the deployed directory read-only.
* ``check-projection``           — assert a deployed ``icons.json`` is exactly
                                   the projection of the deployed corpus
                                   ``<install>/icon-mappings/icons.yaml``.
* ``check-wlogout``              — assert every ``wlogout`` variant output exists
                                   under the rendered ``current/icons`` dir.

The corpus mapping is the authority for groups and their surfaces. A consumer
declaration never invents a group, and a category's resolved surface must be
served by every group the category paints.

Exit status: 0 on success, 1 on a contract violation (the message names the
consumer/id/group/surface or the platform/corpus tag), 2 on usage/IO errors.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ICON_CONSUMER_VERSION = 1

SURFACES = ("wallpaper", "dark-glass", "solid")

#: The context -> default surface map from `ports/icon-consumers.ts`
#: (`ICON_SURFACE_FOR_CONTEXT`). A category's explicit `surface` overrides it.
CONTEXT_SURFACES: dict[str, str] = {
    "bar": "wallpaper",
    "window": "dark-glass",
    "panel": "dark-glass",
    "card": "dark-glass",
    "cell": "dark-glass",
    "control": "dark-glass",
    "pill": "dark-glass",
    "overlay": "solid",
}

CONSUMER_ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")


class RuleError(Exception):
    """A declaration, corpus, or projection violates the contract."""


def _load_yaml(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuleError(f"cannot read {path}: {exc}") from exc
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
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


def _string_list(value: Any, where: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise RuleError(f"{where} must be a non-empty list")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise RuleError(f"{where} entry {item!r} is not a non-empty string")
        if item in out:
            raise RuleError(f"{where} lists {item!r} twice")
        out.append(item)
    return out


def category_surface(category: dict[str, Any], where: str) -> str:
    """`category.surface ?? CONTEXT_SURFACES[category.context]`."""
    context = category.get("context")
    if context not in CONTEXT_SURFACES:
        raise RuleError(
            f"{where} context {context!r} is not one of {sorted(CONTEXT_SURFACES)}"
        )
    explicit = category.get("surface")
    if explicit is not None:
        if explicit not in SURFACES:
            raise RuleError(f"{where} surface {explicit!r} is not one of {list(SURFACES)}")
        return str(explicit)
    return CONTEXT_SURFACES[str(context)]


def normalize_declaration(
    raw: Any, corpus: dict[str, Any], *, where: str
) -> dict[str, Any]:
    """Validate one declaration against the corpus and return its canonical form."""
    if not isinstance(raw, dict):
        raise RuleError(f"{where} must be a mapping")
    if raw.get("version") != ICON_CONSUMER_VERSION:
        raise RuleError(
            f"{where} version {raw.get('version')!r} is not supported "
            f"(expected {ICON_CONSUMER_VERSION})"
        )
    consumer_id = raw.get("id")
    if not isinstance(consumer_id, str) or not CONSUMER_ID_RE.match(consumer_id):
        raise RuleError(f"{where} id {consumer_id!r} is not a kebab-case slug")

    surfaces = _string_list(raw.get("surfaces"), f"consumer {consumer_id!r}: surfaces")
    for surface in surfaces:
        if surface not in SURFACES:
            raise RuleError(
                f"consumer {consumer_id!r}: surface {surface!r} is not one of "
                f"{list(SURFACES)}"
            )

    groups = _string_list(raw.get("groups"), f"consumer {consumer_id!r}: groups")

    categories = raw.get("categories")
    if not isinstance(categories, list) or not categories:
        raise RuleError(f"consumer {consumer_id!r}: categories must be a non-empty list")

    labels: set[str] = set()
    claimed: set[str] = set()
    used_surfaces: set[str] = set()
    normalized_categories: list[dict[str, Any]] = []
    for index, category in enumerate(categories):
        where_category = f"consumer {consumer_id!r}: category[{index}]"
        if not isinstance(category, dict):
            raise RuleError(f"{where_category} must be a mapping")
        label = category.get("label")
        if not isinstance(label, str) or not label.strip():
            raise RuleError(f"{where_category} label must be a non-empty string")
        if label in labels:
            raise RuleError(f"consumer {consumer_id!r}: category label {label!r} repeated")
        labels.add(label)
        where_category = f"consumer {consumer_id!r}: category {label!r}"
        surface = category_surface(category, where_category)
        used_surfaces.add(surface)
        category_groups = _string_list(
            category.get("groups"), f"{where_category} groups"
        )
        for group in category_groups:
            if group not in groups:
                raise RuleError(
                    f"{where_category} uses group {group!r}, which is not in the "
                    f"consumer's flat groups list"
                )
            if group not in corpus:
                raise RuleError(
                    f"{where_category}: group {group!r} is not in the corpus "
                    f"(consumer {consumer_id!r}, surface {surface!r})"
                )
            served = group_surfaces(corpus[group])
            if surface not in served:
                raise RuleError(
                    f"{where_category}: group {group!r} does not serve surface "
                    f"{surface!r} (it serves {served}); consumer {consumer_id!r}"
                )
            claimed.add(group)

        opens_from = category.get("opens_from")
        if opens_from is not None:
            if category.get("context") == "bar":
                raise RuleError(
                    f"{where_category}: a bar category cannot declare opens_from"
                )
            _string_list(opens_from, f"{where_category} opens_from")

        normalized_category: dict[str, Any] = {
            "label": label,
            "context": category["context"],
        }
        if category.get("surface") is not None:
            normalized_category["surface"] = category["surface"]
        normalized_category["groups"] = list(category_groups)
        if opens_from is not None:
            normalized_category["opens_from"] = list(opens_from)
        normalized_categories.append(normalized_category)

    unclaimed = [group for group in groups if group not in claimed]
    if unclaimed:
        raise RuleError(
            f"consumer {consumer_id!r}: group(s) {unclaimed} are in the flat "
            "groups list but no category paints them"
        )

    if set(surfaces) != used_surfaces:
        raise RuleError(
            f"consumer {consumer_id!r}: declared surfaces {surfaces} must equal "
            f"the union of the categories' resolved surfaces {sorted(used_surfaces)}"
        )

    return {
        "version": ICON_CONSUMER_VERSION,
        "id": consumer_id,
        "surfaces": list(surfaces),
        "groups": list(groups),
        "categories": normalized_categories,
    }


def _load_app_declarations(
    install_dir: Path, apps_file: Path
) -> list[tuple[str, Any]]:
    document = _load_yaml(apps_file)
    if not isinstance(document, dict) or not isinstance(document.get("apps"), list):
        raise RuleError(f"{apps_file} must be a mapping with an apps list")
    found: list[tuple[str, Any]] = []
    for entry in document["apps"]:
        if not isinstance(entry, dict):
            raise RuleError(f"{apps_file}: every app entry must be a mapping")
        app_id = entry.get("app")
        install_dir_name = entry.get("installDir")
        tag = entry.get("tag")
        if not all(isinstance(value, str) and value for value in (app_id, install_dir_name, tag)):
            raise RuleError(
                f"{apps_file}: app entry {entry!r} must carry app/installDir/tag"
            )
        declaration = (
            install_dir / "apps" / str(install_dir_name) / str(tag) / "icon-consumers.yaml"
        )
        if declaration.is_file():
            found.append(
                (f"app {app_id!r} tag {tag!r} ({declaration})", _load_yaml(declaration))
            )
    return found


def _load_composition_declarations(list_file: Path) -> list[tuple[str, Any]]:
    if not list_file.is_file():
        raise RuleError(
            f"composition icon-consumer list {list_file} is missing; "
            "declare every non-AGS consumer there"
        )
    document = _load_yaml(list_file)
    if not isinstance(document, dict):
        raise RuleError(f"{list_file} must be a mapping")
    if document.get("version") != ICON_CONSUMER_VERSION:
        raise RuleError(
            f"{list_file} version {document.get('version')!r} is not supported "
            f"(expected {ICON_CONSUMER_VERSION})"
        )
    consumers = document.get("consumers")
    if not isinstance(consumers, list) or not consumers:
        raise RuleError(f"{list_file} consumers must be a non-empty list")
    return [(f"composition list {list_file}", entry) for entry in consumers]


def discover_declarations(
    install_dir: Path, apps_file: Path, list_file: Path
) -> list[tuple[str, Any]]:
    """Every declaration source: installed app tags, then the composition list."""
    return _load_app_declarations(install_dir, apps_file) + _load_composition_declarations(
        list_file
    )


def expected_declarations(
    install_dir: Path, apps_file: Path, list_file: Path, corpus: dict[str, Any]
) -> dict[str, tuple[str, dict[str, Any]]]:
    """Validate every source declaration and key it by unique consumer id."""
    expected: dict[str, tuple[str, dict[str, Any]]] = {}
    for source, raw in discover_declarations(install_dir, apps_file, list_file):
        normalized = normalize_declaration(raw, corpus, where=source)
        consumer_id = str(normalized["id"])
        if consumer_id in expected:
            first_source = expected[consumer_id][0]
            raise RuleError(
                f"consumer id {consumer_id!r} is declared twice: "
                f"{first_source} and {source}"
            )
        expected[consumer_id] = (source, normalized)
    return expected


def _write_declaration(path: Path, declaration: dict[str, Any]) -> bool:
    content = yaml.safe_dump(declaration, sort_keys=False, allow_unicode=True)
    try:
        if path.read_text(encoding="utf-8") == content:
            return False
    except OSError:
        pass
    path.write_text(content, encoding="utf-8")
    return True


def compose(
    install_dir: Path, apps_file: Path, list_file: Path, output_dir: Path, corpus_file: Path
) -> tuple[list[str], int]:
    """Write one canonical file per expected consumer; prune stale files."""
    corpus = load_corpus(corpus_file)
    expected = expected_declarations(install_dir, apps_file, list_file, corpus)
    output_dir.mkdir(parents=True, exist_ok=True)
    updated = 0
    for consumer_id, (_, declaration) in expected.items():
        updated += int(_write_declaration(output_dir / f"{consumer_id}.yaml", declaration))
    for stale in output_dir.glob("*.yaml"):
        if stale.stem not in expected:
            stale.unlink()
            updated += 1
    return sorted(expected), updated


def check_consumers(
    install_dir: Path,
    apps_file: Path,
    list_file: Path,
    output_dir: Path,
    corpus_file: Path,
) -> list[str]:
    """Assert the deployed directory is exactly the expected, valid composition."""
    corpus = load_corpus(corpus_file)
    expected = expected_declarations(install_dir, apps_file, list_file, corpus)
    if not output_dir.is_dir():
        raise RuleError(
            f"composed icon-consumer directory {output_dir} is missing; run the "
            "icon-consumers role"
        )
    expected_names = {f"{consumer_id}.yaml" for consumer_id in expected}
    actual_names = {path.name for path in output_dir.glob("*.yaml")}
    if actual_names != expected_names:
        missing = sorted(expected_names - actual_names)
        unexpected = sorted(actual_names - expected_names)
        raise RuleError(
            "composed icon-consumer set is stale: "
            f"missing={missing}, unexpected={unexpected} "
            f"(expected ids={sorted(expected)})"
        )
    for consumer_id, (source, declaration) in expected.items():
        path = output_dir / f"{consumer_id}.yaml"
        raw = _load_yaml(path)
        deployed = normalize_declaration(raw, corpus, where=f"composed {path}")
        if deployed != declaration:
            raise RuleError(
                f"composed {path} does not match the declaration at {source} "
                f"(consumer {consumer_id!r}); re-run the icon-consumers role"
            )
    return sorted(expected)


def _projection_bytes(corpus: dict[str, Any]) -> bytes:
    """The runtime's `icons.json` wire format: indent=2, sorted, trailing NL."""
    manifest = {"schemaVersion": 2}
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


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "compose":
            ids, updated = compose(
                args.install_dir,
                args.apps_file,
                args.list_file,
                args.output_dir,
                args.corpus_file,
            )
            print(
                f"icon-consumers: composed {len(ids)} consumer(s), "
                f"updated={updated}: {', '.join(ids)}"
            )
        elif args.command == "check-consumers":
            ids = check_consumers(
                args.install_dir,
                args.apps_file,
                args.list_file,
                args.output_dir,
                args.corpus_file,
            )
            print(f"icon-consumers: PASS {len(ids)} consumer(s): {', '.join(ids)}")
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
