---
id: REQ-081
title: "Mirror dotfiles-assets v1.2.1 (restored skins rules) and release 0.1.113"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-081/
branch: ticket/REQ-081-assets-v121
---

# Mirror dotfiles-assets v1.2.1

`dotfiles-assets v1.2.1` is a PATCH release: it restores the
`v0.22.3`-`v0.22.6` skins rules that were lost at `v0.23.0`. No schema,
path or token change: the corpus stays `schema_major 2`, the skins plane
still vendors contracts `v0.14.0`, the template class and the five skins
manifests / ten CSS targets / two artifact templates are unchanged.

The composition adopts `dotfiles-assets v1.2.1`, so the engine's assets
mirror must move `v1.2.0 -> v1.2.1` in one pin-only change.

## Requirement

- `ansible/roles/assets/vars/main.yml` `assets_pinned_tag` is `v1.2.1`; the
  verify mirror `verify_assets_pinned_tag` and every role that mirrors the
  assets tag (`btop_config`, `compositor_configs`, `config_copies`,
  `display_manager`, `kitty_config`, `wlogout_config`, `zsh_config`) name
  `v1.2.1`; `pin-audit` ties them to the tuple.
- The composition fixture tuple pins `dotfiles-assets: v1.2.1`; the fixture
  `assets.yaml` tag and its `assets/v1.2.1/` source paths move; the assets-tag
  assertions and corpus-description references in `tests/unit/` follow.
- No active `v1.2.0` assets mirror remains in `ansible/` or `tests/`;
  historical CHANGELOG/ticket prose is untouched.
- No engine behavior change: the corpus `schema_major` stays 2 (icons and
  skins), the skins plane still vendors contracts `v0.14.0`, the templates
  class is unchanged, and `icons.json` is still verified by producer/byte
  equality.
- Release engine `v0.1.113`; the composition can pin it.

## Acceptance

- [x] `make gates-pin` exits 0 with `assets=v1.2.1` — PASS.
  `pin-audit: PASS (assets=v1.2.1, contracts=v0.14.0, platform=v1.4.1, apps=7,
  skins=5, targets=10, artifacts=2)`.
- [x] `make assets-parity` exits 0 with 0 skipped tests against `v1.2.1` —
  PASS (`10 tests executed, 0 skipped`).
- [x] Pin-only release proof per the Makefile pin-lane rule (`gates-pin` +
  `assets-parity` + `release-preflight`); the full `gates` (test + hermetic,
  ~2 h) is not required for a version/fixture-only change.
- [x] `make release-preflight TAG=v0.1.113` — every check PASS except the
  inherent worktree `branch` check (expected `main`).
- [x] Annotated tag `v0.1.113` created, `main` fast-forwarded/pushed with it.

## Closure evidence

- `pin-audit: PASS (assets=v1.2.1, contracts=v0.14.0, platform=v1.4.1, apps=7,
  skins=5, targets=10, artifacts=2)`
- `assets-parity: PASS (10 tests, 0 skipped)` against
  `dotfiles-assets @ v1.2.1`.
- `release-preflight TAG=v0.1.113`: worktree/version/tag/tag-local/tag-remote/
  changelog/lock/pin-audit/ci-gates-parity/docs-check/release-tests all PASS;
  only `branch` fails by construction inside a worktree (`ticket/REQ-081-assets-v121`,
  expected `main`).
- Targeted unit assertions touched by the mirror pass:
  `test_display_manager_role.py::TestSddmVars::test_assets_pin_is_v064`,
  `test_verify_role.py::TestVerifyVars::test_skins_pin_is_v0180_with_the_v0110_contract_and_templates`
  (assets-tag assertion at `tests/unit/test_verify_role.py:2288`),
  `test_yaml_manifest_reader.py::TestYamlManifestReaderPerKindSchemas`,
  `test_ags_apps_units_role.py::TestAllStandaloneFixture`.

## Evidence

- `dotfiles-assets v1.2.1` is an annotated tag:
  `git -C ../dotfiles-assets rev-parse -q --verify v1.2.1^{tag}` →
  `6acc016228b3b47cee3c794c1984fe4da5e2284b`
  (`git cat-file -t v1.2.1` → `tag`).
- `dotfiles-assets v1.2.1` commit:
  `git -C ../dotfiles-assets rev-parse v1.2.1^{commit}` →
  `534f7cb14e1ce4ed6ac22d24ecb8ff8e974e4c18`.
- No active `v1.2.0` remains in `ansible/` or `tests/`:
  `grep -rn "v1\.2\.0" ansible tests` → no matches (exit 1). Historical
  CHANGELOG/ticket prose is untouched (`CHANGELOG.md` keeps its `v1.2.0`
  mentions from earlier releases).

## Deviations

- Pre-existing, unrelated failure on the base commit: the targeted run of
  `test_verify_role.py::TestVerifyVars::test_skins_pin_is_v0180_with_the_v0110_contract_and_templates`
  fails at `tests/unit/test_verify_role.py:2319` (`len(verify_skins_token_paths)
  == 65`, observed 72) both here and on `main` at `v0.1.112`; the assets-tag
  assertion earlier in the same test passes. Left untouched (out of scope).
- `make release-preflight` reports the worktree `branch` check as FAIL by
  construction until the merge to `main`.
