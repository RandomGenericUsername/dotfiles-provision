---
id: REQ-073
title: "Mirror ags-platform v1.3.0 (surface-aware icon chain, schemaVersion 2) and release 0.1.105"
kind: requirement
status: in-progress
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

- [ ] `make gates-pin` exits 0 with `platform=v1.3.0`.
- [ ] `make assets-parity` exits 0 with 0 skipped tests.
- [ ] `make gates` exits 0 (release proof).
- [ ] `make release-preflight TAG=v0.1.105` has no version/tag/changelog failure.
- [ ] Annotated tag `v0.1.105` created, `main` fast-forwarded/pushed with it.
