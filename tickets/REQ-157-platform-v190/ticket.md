---
id: REQ-157
title: "Mirror ags-platform v1.9.0 and the consumer-manifest app generation"
kind: requirement
status: done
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

- [x] Platform mirror `v1.9.0` in role + verify; projection matches assets
      `v1.5.0` (27 groups).
- [x] Fixtures/assertions carry the released app tags.
- [x] Targeted modules, `make gates-pin`, release preflight green.
- [x] Annotated `v0.1.125`; composition pins reported.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.0,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.125 (on main) -> PASS (12 checks)
pytest test_ags_platform_role -> 16 passed
pytest test_icon_consumers_role -> 38 passed
pytest test_verify_role (Vars + AssetsSchemaWindow + Playbook) -> 58 passed
pytest test_pin_audit + test_composition_seam -> 24 passed
pytest test_ags_apps_units_role (tuple + fixture pins) -> 2 passed
git tag -n1 v0.1.125 ->
  v0.1.125  dotfiles-provision v0.1.125: mirror ags-platform v1.9.0 and the consumer-manifest app tags
tag object c6daa7d93b00a3fd51852b11442172ec8c4a5ba1 ->
  commit c0f242cc7bdcacf0f4f83d76be34338250fdb535
```

Composition pin values for the mechanical bump (reported, not edited here):

```text
dotfiles/provisioning/installer.pin: v0.1.125
dotfiles/provisioning/program-tuple.yaml: ags-platform v1.9.0,
  dotfiles-assets v1.5.0, contracts v0.14.0
dotfiles/provisioning/assets.yaml: tag v1.5.0
dotfiles/provisioning/apps.yaml: bar v0.8.0, notifications v0.5.4,
  capture v0.8.0, clipboard v0.7.6, wallpaper-selector v0.7.0,
  icme v0.17.0, btop-theme-studio v0.5.2
```

`ags-platform v1.9.0` vendors the `dotfiles-assets v1.5.0` projection
(schemaVersion 2, 27 groups), resolving the v0.1.124 projection caveat.
