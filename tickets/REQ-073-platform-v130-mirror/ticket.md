---
id: REQ-073
title: "Mirror ags-platform v1.3.0 (surface-aware icon chain, schemaVersion 2) and release 0.1.105"
kind: requirement
status: done
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-073/
branch: ticket/REQ-073-platform-v130-mirror
---

# Mirror ags-platform v1.3.0

`ags-platform v1.3.0` ships the surface-aware icon chain and a
`schemaVersion: 2` `icons.json` projected from the already-adopted
`dotfiles-assets v1.0.0` corpus. The composition moves its `program-tuple.yaml`
`ags-platform` pin to `v1.3.0`, so `make deploy-coverage` fails until the engine
mirror resolves that tag:

```text
FAIL: dotfiles/provisioning/program-tuple.yaml: ansible/roles/ags_platform/vars/main.yml
`ags_platform_version` = 'v1.2.0' does not resolve 'v1.3.0'
```

## Requirement

- `ansible/roles/ags_platform/vars/main.yml` `ags_platform_version` is `v1.3.0`;
  `ansible/roles/verify/vars/main.yml` `verify_ags_platform_version` mirrors it.
- The composition fixture tuple pins `ags-platform: v1.3.0` and the hardcoded
  unit-dir/pin/shortcut assertions in `tests/unit/` follow it.
- No active `v1.2.0` platform mirror remains in `ansible/` or `tests/`;
  historical CHANGELOG/ticket prose is untouched. Every other pin
  (contracts `v0.14.0`, assets `v1.0.0`, the seven app tags) is unchanged.
- No engine behavior change: the platform's `icons.json` producer/byte-equality
  checks are schema-agnostic, so `schemaVersion: 2` needs no verify edit.
- Release engine `v0.1.105`; the composition can pin it.

## Acceptance

- [x] `make gates-pin` exits 0 with `platform=v1.3.0`.
- [x] `make assets-parity` exits 0 with 0 skipped tests.
- [x] `make gates` exits 0 (release proof).
- [x] `make release-preflight TAG=v0.1.105` has no version/tag/changelog failure.
- [x] Annotated tag `v0.1.105` created, `main` fast-forwarded/pushed with it.

## Closure (2026-11-29)

Released as `v0.1.105` (implementation commit `8597a94`; tag on the closure
commit that carries this evidence).

Gate choice: **full `make gates`** because this is a release commit. The change
itself is pin-only (no verify/schema behavior), so `make gates-pin` is the
narrow gate and `make gates` is the release proof.

| Gate | Result |
| --- | --- |
| `make gates-pin` | PASS (rc `0`) |
| pin-audit | `PASS (assets=v1.0.0, contracts=v0.14.0, platform=v1.3.0, apps=7, skins=5, targets=10, artifacts=2)` |
| lint | `All checks passed!` |
| ci-gates-parity | `PASS gates=['docs-check', 'hermetic', 'lint', 'lock-check', 'test']` |
| `make gates` | PASS (`GATES_RC=0`, all five members) |
| test | `1113 passed, 35 skipped, 90 deselected in 3705.65s (1:01:45)` |
| hermetic | `1110 passed, 38 skipped, 90 deselected in 3173.48s (0:52:53)` |
| lock-check | `Resolved 33 packages in 4ms` (`uv lock --check` clean) |
| docs-check | silent pass (in-chain; `GATES_RC=0` stops only on failure) |
| `make assets-parity` | `PASS assets-parity: 10 tests executed, 0 skipped` (`dotfiles-assets @ v1.0.0`) |
| `make release-preflight TAG=v0.1.105` | 11 PASS / 1 FAIL (see below) |

Preflight detail: the sole failure is `branch` (`on
ticket/REQ-073-platform-v130-mirror, expected main`), inherent to the worktree
release flow. Version, tag-local, tag-remote, changelog, lock, pin-audit, CI
parity, docs-check and the release-sensitive tests PASS.

Test counts are identical to `v0.1.104` (`1113 passed, 35 skipped`; hermetic
`1110 passed, 38 skipped`), i.e. the mirror adds no test surface and drops none.

Engine pins after this release: platform **v1.3.0**, contracts **v0.14.0**,
assets **v1.0.0**, apps unchanged (bar `v0.6.37`, notifications `v0.5.2`,
capture `v0.7.2`, clipboard `v0.6.2`, wallpaper-selector `v0.5.2`, icme
`v0.5.2`, btop-theme-studio `v0.5.2`).

Unit-file evidence for "no engine change": all nine
`verify_ags_platform_unit_files` entries exist at `v1.3.0`
(`git ls-tree -r --name-only v1.3.0` in `ags-platform` shows `package.json`,
`index.ts`, `icons.json`, `ports/{event-client,icon-source,reactive,icon-manifest}.ts`,
`adapters/{event-bus,icon-registry,astal}.ts`). `v1.3.0` is an annotated tag
(`git rev-parse -q --verify v1.3.0^{tag}` → `b82bffd…`).

## Deviations

- A first ad-hoc targeted run over `tests/unit/test_ags_apps_units_role.py` +
  `tests/unit/test_ags_platform_role.py` was stopped after ~20 min: those
  modules run real seven-app `ansible-playbook` installs and are the bulk of
  the suite's wall time. The authoritative `make gates` run covers the same
  modules (and more) and passed; the targeted run is not cited as evidence.
- `dotfiles-v3`'s `dotfiles/provisioning/installer.pin` still reads `v0.1.102`
  in both `main` and the `REQ-149` worktree; moving it to `v0.1.105` is the
  composition's change, not this repo's.
