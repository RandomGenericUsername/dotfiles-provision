---
id: REQ-075
title: "Widen the icons schema support window to schema_major 2 and release 0.1.107"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-075/
branch: ticket/REQ-075-schema-support-icons
---

# Widen the icons schema support window

The composition now pins `dotfiles-assets v1.2.0`, whose `icons/schema.json`
declares `schema_major: 2` (typed token families, styles dimension,
`surface_styles`). The engine's AD-12 consumer support window still accepted
only `icons: 1`, so the first real provision failed at the assets role
assertion:

```
assets : Assert the pinned icons schema_major is in the consumer support window
... declares schema_major 2, but this consumer supports icons schema_major 1
```

This is the deliberate MAJOR widening the error names: the consumer (runtime
v1.7.1 + platform v1.4.1) reads schema_major 2.

## Acceptance

- [x] `assets_schema_support.icons` and `verify_assets_schema_support.icons`
      both name `2`; every other class window unchanged.
- [x] `make gates-pin` exits 0 with `assets=v1.2.0`, `platform=v1.4.1`.
- [x] `make assets-parity` exits 0 (0 skipped) against `v1.2.0`.
- [ ] `make release-preflight TAG=v0.1.107` has no version/tag/changelog failure.
- [x] Annotated tag `v0.1.107` created, `main` fast-forwarded/pushed.
- [ ] A real `./bootstrap.sh` converges past the assets role assertion.

## Evidence

- `pin-audit: PASS (assets=v1.2.0, contracts=v0.14.0, platform=v1.4.1)`
- `assets-parity: PASS (10 tests, 0 skipped)` against `dotfiles-assets @ v1.2.0`
- `release-preflight`: all checks PASS except the inherent worktree `branch` check.
- Convergence proof: the bootstrap re-run after the composition pin moves.
