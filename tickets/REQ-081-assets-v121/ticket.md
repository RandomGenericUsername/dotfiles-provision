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

- [ ] `make gates-pin` exits 0 with `assets=v1.2.1` — PASS.
- [ ] `make assets-parity` exits 0 with 0 skipped tests against `v1.2.1` — PASS.
- [ ] Pin-only release proof per the Makefile pin-lane rule (`gates-pin` +
  `assets-parity` + `release-preflight`); the full `gates` (test + hermetic,
  ~2 h) is not required for a version/fixture-only change.
- [ ] `make release-preflight TAG=v0.1.113` — every check PASS except the
  inherent worktree `branch` check (expected `main`).
- [ ] Annotated tag `v0.1.113` created, `main` fast-forwarded/pushed with it.

## Evidence

- `dotfiles-assets v1.2.1` is an annotated tag:
  `git -C ../dotfiles-assets rev-parse -q --verify v1.2.1^{tag}` → `…`.
- `dotfiles-assets v1.2.1` commit:
  `git -C ../dotfiles-assets rev-parse v1.2.1^{commit}` → `…`.

## Deviations

- Filled at closure.
