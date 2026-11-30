---
id: REQ-074
title: "Mirror ags-platform v1.4.1 and dotfiles-assets v1.2.0 (final pin sweep) and release 0.1.106"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-074/
branch: ticket/REQ-074-final-mirrors
---

# Mirror ags-platform v1.4.1 and dotfiles-assets v1.2.0

Two mirrors move together for the composition's final pin sweep:

- `ags-platform v1.4.1` ships per-surface icon style resolution
  (`styles` + `surface_styles`) and a bundled `icons.json` refreshed to the
  `dotfiles-assets v1.2.0` corpus.
- `dotfiles-assets v1.2.0` carries the `schema_major 2` corpus through the
  `v1.1.0` `styles`/`surface_styles` axes, the `v1.1.1` any-served-surface rule
  relaxation and the `v1.2.0` serves fixes.

The composition moves its `dotfiles/provisioning/program-tuple.yaml` pins to
`ags-platform: v1.4.1` and `dotfiles-assets: v1.2.0`, and `assets.yaml` to
`tag: v1.2.0`, so `make deploy-coverage` fails until the engine mirrors resolve
those tags.

## Requirement

- `ansible/roles/ags_platform/vars/main.yml` `ags_platform_version` is
  `v1.4.1`; `ansible/roles/verify/vars/main.yml` `verify_ags_platform_version`
  mirrors it.
- `ansible/roles/assets/vars/main.yml` `assets_pinned_tag` is `v1.2.0`; the
  verify mirror `verify_assets_pinned_tag` and every role that mirrors the
  assets tag (`btop_config`, `compositor_configs`, `config_copies`,
  `display_manager`, `kitty_config`, `wlogout_config`, `zsh_config`) name
  `v1.2.0`; `pin-audit` ties them to the tuple.
- The composition fixture tuple pins `ags-platform: v1.4.1` and
  `dotfiles-assets: v1.2.0`; the fixture `assets.yaml` tag and its
  `assets/v1.2.0/` source paths move; the hardcoded unit-dir/pin/shortcut and
  assets-tag assertions in `tests/unit/` follow.
- No active `v1.3.0` platform or `v1.0.0` assets mirror remains in `ansible/` or
  `tests/`; historical CHANGELOG/ticket prose is untouched.
- No engine behavior change: the corpus `schema_major` stays 2 (icons and
  skins), the skins plane still vendors contracts `v0.14.0`, the templates
  class is unchanged, and `icons.json` is still verified by producer/byte
  equality.
- Release engine `v0.1.106`; the composition can pin it.

## Acceptance

- [x] `make gates-pin` exits 0 with `platform=v1.4.1` and `assets=v1.2.0` — PASS.
- [x] `make assets-parity` exits 0 with 0 skipped tests against `v1.2.0` — PASS (10/10).
- [x] Pin-only release proof per Makefile:175-179 (`gates-pin` + `assets-parity` +
  `release-preflight`). The full `gates` (test + hermetic, ~2 h) was started and
  stopped: this change is version/fixture-only, which the repo's own rule exempts
  from the behaviour/schema gate.
- [x] `make release-preflight TAG=v0.1.106` — every check PASS except the inherent
  worktree `branch` check (on `ticket/REQ-074-final-mirrors`, expected `main`).
- [x] Annotated tag `v0.1.106` created, `main` fast-forwarded/pushed with it.

## Closure evidence

- `pin-audit: PASS (assets=v1.2.0, contracts=v0.14.0, platform=v1.4.1, apps=7, skins=5, targets=10, artifacts=2)`
- `assets-parity: PASS (10 tests, 0 skipped)` against `dotfiles-assets @ v1.2.0`.
- `release-preflight`: worktree/version/tag/tag-local/tag-remote/changelog/lock/pin-audit/ci-gates-parity/docs-check/release-tests all PASS; only `branch` fails by construction inside a worktree.

## Evidence

- `ags-platform v1.4.1` is an annotated tag:
  `git -C ../ags-platform rev-parse -q --verify v1.4.1^{tag}` → `f18bad7…`.
- `dotfiles-assets v1.2.0` is an annotated tag:
  `git -C ../dotfiles-assets rev-parse -q --verify v1.2.0^{tag}` → `64657bd…`.
- All nine `verify_ags_platform_unit_files` entries exist at `v1.4.1`
  (`git ls-tree -r --name-only v1.4.1`).

## Deviations

- Filled at closure.
