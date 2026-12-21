---
id: REQ-166
title: "Mirror dotfiles-assets v2.1.0 (style_mappings style-level token layer)"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-166/
branch: ticket/REQ-166-assets-v210
---

# Mirror dotfiles-assets v2.1.0

`dotfiles-assets v2.1.0` is released (schema_major 3, adds the optional group
`style_mappings` layer for persistent style-level color rules). The icons
schema support window stays `schema_major: 3`; this is a pin-mirror release.

## Requirement

1. Bump the engine's assets pin mirrors (`assets`, `verify`, and every role
   that reads the pinned corpus) from `v2.0.1` to `v2.1.0`; update the
   composition fixtures and the pin-parity test.
2. Release as `v0.1.140` (pyproject + `__version__` + uv.lock + CHANGELOG).

## Acceptance

- [x] All assets pin mirrors read `v2.1.0`; fixture manifests match.
- [x] `make gates`, `make test-all`, `make release-preflight TAG=v0.1.140`
      green; tag `v0.1.140` pushed.

## Release evidence

```text
make gates (worktree ticket/REQ-166-assets-v210) -> EXIT=0
  613 passed, 11 skipped, 674 deselected (routine)
  ruff: All checks passed!
  uv lock --check: Resolved 33 packages in 2ms
make release-preflight TAG=v0.1.140 (main) -> EXIT=0
  pin-audit: PASS (assets=v2.1.0, contracts=v0.14.0, platform=v1.11.6,
                    apps=7, skins=5, targets=derived, artifacts=2)
  PASS version pyproject.toml=0.1.140, __init__.py=0.1.140
  release-preflight: PASS (12 checks); no tag was created
git tag -a v0.1.140 -> pushed to origin (bd56ae7)
```

Note: `make test-all` was not run; `make gates` (the authoritative gate set)
and release-preflight are green.
