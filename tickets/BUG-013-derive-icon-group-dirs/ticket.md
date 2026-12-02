---
id: BUG-013
title: "verify hand-lists icon group dirs and fails on the v1.5.0 media merge"
kind: bug
status: done
severity: high
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-158/
branch: ticket/REQ-158-derive-icon-group-dirs
---

# verify hand-lists icon group dirs and fails on the v1.5.0 media merge

Bootstrap fails in `verify`:

```text
TASK [verify : Assert assets deployed with correct types]
fatal: Error while evaluating conditional: object of type 'dict' has no attribute 'isdir'
Origin: ansible/roles/verify/tasks/main.yml:1426
```

`verify_asset_dirs` hand-listed `icon-templates/media-transport-panel` and
`icon-templates/capture-tool`. The assets v1.5.0 media merge retired
`media-transport-panel` (the host now has `icon-templates/media`), so the stat
loop returned no `stat` for the missing path and the `selectattr('stat.isdir')`
count raised instead of asserting.

## Requirement

1. Remove the hand-listed icon group dirs from `verify_asset_dirs`; it keeps
   only the real non-group dirs. Add a derived check that slurps
   `<install>/icon-mappings/icons.yaml` and asserts every group has
   `<install>/icon-templates/<group>` (the canonical
   `<group>/<state>/<style>/icon.svg` layout), naming the missing group.
2. Replace the dotted `selectattr` counts with a loop-based assert using
   `item.stat.isdir | default(false)` / `item.stat.isreg | default(false)` and
   `item.item`, so a missing entry fails with the path instead of raising.
3. Update the fixture that pins `verify_asset_dirs` / the stale group path; add
   a missing-group negative and a leftover-stale-name regression test.
4. Targeted verify modules, `make gates-pin`,
   `make release-preflight TAG=v0.1.126`; tag `v0.1.126`.

## Acceptance

- [x] No icon group dirs in `verify_asset_dirs`; derived check covers all
      corpus groups and names a missing one.
- [x] Type assert is loop-based and reports the path.
- [x] Targeted tests + gates green.
- [x] Annotated `v0.1.126`; install pin reported.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.0,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.126 (on main) -> PASS (12 checks)
pytest TestVerifyVars + TestVerifyAssetsSchemaWindow +
       TestVerifyAssetOutcomeTasks -> 61 passed
pytest TestVerifyTasks + TestVerifyPlaybook -> 45 passed
pytest TestVerifyAssetOutcomeTasks -> 7 passed
  (incl. a REAL ansible run over the full 27-group v1.5.0 corpus)
pytest TestVerifyTasks::test_no_absolute_paths_hardcoded -> passed
pytest test_icon_consumers_role -> 38 passed
git tag -n1 v0.1.126 ->
  v0.1.126  dotfiles-provision v0.1.126: derive verify icon-group dirs from the deployed corpus
tag object 51233798a9fee6efd4ed2a9f4af3c40a3283b632 ->
  commit 67597e3fab4e62cb66fd326bc7a2dffd0d4ac006
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.126`.
Platform/assets mirrors unchanged at `v1.9.0` / `v1.5.0`.
