---
id: REQ-163
title: "Mirror ags-platform v1.9.2 (slot spot field)"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-163/
branch: ticket/REQ-163-platform-v192
---

# Mirror ags-platform v1.9.2

`ags-platform v1.9.2` is released (the slot `spot` field). The engine's static
platform mirror must move to `v1.9.2` or the composition pin will fail.

## Requirement

1. Bump `ags_platform_version` and `verify_ags_platform_version` to `v1.9.2`;
   update the platform role/verify fixtures, assertions and the fixture
   program-tuple.
2. Targeted platform/verify/pin-audit tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.131`; tag `v0.1.131`.

## Acceptance

- [x] Platform mirror `v1.9.2`; projection matches assets `v1.5.0`.
- [x] Targeted tests + gates green; `v0.1.131` tagged.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.2,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.131 (on main) -> PASS (12 checks)
pytest test_pin_audit + test_ags_platform_role +
       test_ags_apps_units_role (tuple + fixture pins) +
       TestVerifyVars + TestVerifyAgsPinMirror -> 80 passed
pytest test_icon_consumers_role -> 45 passed
projection: platform v1.9.2 icons.json byte-equals the assets v1.5.0
            projection (schemaVersion 2, 27 groups, 28173 bytes)
git tag -n1 v0.1.131 ->
  v0.1.131  dotfiles-provision v0.1.131: mirror ags-platform v1.9.2
tag object 9ae5e05f72631823e731c61036074d226c7152b9 ->
  commit 6295613b10975d61db160c658c4c32c9eaa68098
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.131`.
Platform/assets mirrors: `v1.9.2` / `v1.5.0`.
