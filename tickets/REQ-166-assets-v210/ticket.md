---
id: REQ-166
title: "Mirror dotfiles-assets v2.1.0 (style_mappings style-level token layer)"
kind: requirement
status: in-progress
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

- [ ] All assets pin mirrors read `v2.1.0`; fixture manifests match.
- [ ] `make gates`, `make test-all`, `make release-preflight TAG=v0.1.140`
      green; tag `v0.1.140` pushed.

## Release evidence

```text
(filled after gates)
```
