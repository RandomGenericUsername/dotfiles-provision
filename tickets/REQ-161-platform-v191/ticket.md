---
id: REQ-161
title: "Mirror ags-platform v1.9.1 and the consumer-runtime app generation"
kind: requirement
status: done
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

- [x] Platform mirror `v1.9.1` in role + verify; projection matches assets
      `v1.5.0` (27 groups).
- [x] Fixtures/assertions carry the released app tags.
- [x] Targeted tests + gates green; `v0.1.129` tagged.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.1,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.129 (on main) -> PASS (12 checks)
pytest test_pin_audit + test_ags_platform_role +
       test_ags_apps_units_role (tuple + fixture pins) -> 30 passed
pytest test_verify_role (Vars + AgsPinMirror + AssetsSchemaWindow) -> 57 passed
pytest test_icon_consumers_role -> 43 passed
projection: platform v1.9.1 icons.json byte-equals the assets v1.5.0
            projection (schemaVersion 2, 27 groups, 28173 bytes)
git tag -n1 v0.1.129 ->
  v0.1.129  dotfiles-provision v0.1.129: mirror ags-platform v1.9.1 and the consumer-runtime app tags
tag object 57384c287bd50f16c7ac460fbf5ad4b42420006c ->
  commit f8ee6b34ea690e40dff8de05c096e67effef0477
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.129`.
Platform/assets mirrors: `v1.9.1` / `v1.5.0`.
