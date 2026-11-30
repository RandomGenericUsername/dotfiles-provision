---
id: REQ-085
title: "Add the overlay group to the verify skin-manifest fixture and release 0.1.117"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-085/
branch: ticket/REQ-085-skin-fixture-overlay
---

# Add the overlay group to the verify skin-manifest fixture

The verify skin-manifest check requires every CSS token path, including the
seven `surface.overlay.*` paths added with contracts v0.14.0 (REQ-077). The
synthetic skin manifests in `_skin_manifest_body` lacked the overlay group, so
`Assert the deployed skin manifests have the pinned v2 shape` failed in the
autostart/verify tests (red on main; the pin-only lane never ran them).

## Acceptance

- [ ] the fixture manifests define `[groups.surface.overlay]` with the seven
      overlay properties.
- [ ] the autostart/verify tests pass.
- [ ] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.117` clean.
- [ ] Annotated tag `v0.1.117` created, `main` fast-forwarded/pushed.
