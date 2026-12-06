---
id: REQ-165
title: "Mirror dotfiles-runtime v1.7.3"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-165/
branch: ticket/REQ-165-runtime-v173
---

# Mirror dotfiles-runtime v1.7.3

`dotfiles-runtime v1.7.3` is released (defaults merge + defaults hash; its
`version` output is `1.7.3`).

## Requirement

1. Bump the composition fixture `cli-tools.yaml` runtime pin to `v1.7.3`; update
   the cli-tools/verify assertions that pin it.
2. Targeted cli-tools/verify tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.133`; tag `v0.1.133`.

## Acceptance

- [x] Runtime fixture pin `v1.7.3`.
- [x] Targeted tests + gates green; `v0.1.133` tagged.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.2,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.133 (on main) -> PASS (12 checks)
pytest test_cli_tools_role + TestVerifyVars + TestVerifyRuntimePinMirror
  -> 103 passed
git tag -n1 v0.1.133 ->
  v0.1.133  dotfiles-provision v0.1.133: mirror dotfiles-runtime v1.7.3
tag object d9ab66985ac4810e3b3e4d9a3bd47a1046fb24c1 ->
  commit 15241306362ebbae3fed27e4ddee95151a89f9c2
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.133`.
CLI pins: dotfiles-runtime `v1.7.3`; weg `v0.2.0`, itr `v0.6.1`, tpr `v0.4.0`
unchanged. Runtime `version` output is `1.7.3`.
