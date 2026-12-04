---
id: REQ-161
title: "Mirror ags-platform v1.9.1 and the consumer-runtime app generation"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-161/
branch: ticket/REQ-161-platform-v191
---

# Mirror ags-platform v1.9.1 and the consumer-runtime app generation

The engine's static platform mirror was `v1.9.0`, but bar `v0.9.1`,
notifications `v0.5.5`, clipboard `v0.7.7`, capture `v0.8.1`,
wallpaper-selector `v0.7.1` and icme `v0.18.1` import
`ags-platform/adapters/consumer-runtime`, which first exists in `v1.9.1`.
A deployed tuple with `v1.9.0` would fail the app imports.

## Requirement

1. Bump `ags_platform_version` and `verify_ags_platform_version` to `v1.9.1`.
2. Mirror the released app generation: bar `v0.9.1`, notifications `v0.5.5`,
   capture `v0.8.1`, clipboard `v0.7.7`, wallpaper-selector `v0.7.1`,
   icme `v0.18.1`, btop-theme-studio `v0.5.2`; assets stays `v1.5.0`.
3. Update the composition fixtures, the all-standalone app-list fixture, the
   platform/verify assertions and `pin-audit`'s expected app tags; gate the
   `adapters/consumer-runtime.ts` unit file.
4. Targeted platform/verify/pin-audit tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.129`; tag `v0.1.129`.

## Acceptance

- [ ] Platform mirror `v1.9.1` in role + verify; projection matches assets
      `v1.5.0` (27 groups).
- [ ] Fixtures/assertions carry the released app tags.
- [ ] Targeted tests + gates green; `v0.1.129` tagged.
