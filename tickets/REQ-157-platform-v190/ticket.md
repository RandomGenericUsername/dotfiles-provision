---
id: REQ-157
title: "Mirror ags-platform v1.9.0 and the consumer-manifest app generation"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
  design: dotfiles-v3/docs/118-icon-consumer-manifest.md §4
worktree: .worktrees/REQ-157/
branch: ticket/REQ-157-platform-v190
---

# Mirror ags-platform v1.9.0 and the consumer-manifest app generation

The engine's static platform mirror was still `v1.8.2`, while bar `v0.8.0`
and the four app releases import `ags-platform/ports/consumer-manifest`, which
first exists in `v1.9.0`. A provisioned bar would fail its import.

## Requirement

1. Bump `ags_platform_version` and `verify_ags_platform_version` to `v1.9.0`.
2. Mirror the released app generation: bar `v0.8.0`, notifications `v0.5.4`,
   capture `v0.8.0`, clipboard `v0.7.6`, wallpaper-selector `v0.7.0`,
   icme `v0.17.0`, btop-theme-studio `v0.5.2`; assets stays `v1.5.0`.
3. Update the composition fixtures, the all-standalone app-list fixture, the
   platform role assertions and `pin-audit`'s expected app tags.
4. Run the targeted platform/verify/pin-audit/ags-apps-units modules,
   `make gates-pin`, `make release-preflight TAG=v0.1.125`.

## Acceptance

- [ ] Platform mirror `v1.9.0` in role + verify; projection matches assets
      `v1.5.0` (27 groups).
- [ ] Fixtures/assertions carry the released app tags.
- [ ] Targeted modules, `make gates-pin`, release preflight green.
- [ ] Annotated `v0.1.125`; composition pins reported.
