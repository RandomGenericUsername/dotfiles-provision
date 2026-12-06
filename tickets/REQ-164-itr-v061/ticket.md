---
id: REQ-164
title: "Mirror itr v0.6.1 (mapping unset)"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-164/
branch: ticket/REQ-164-itr-v061
---

# Mirror itr v0.6.1

`itr v0.6.1` is released (adds `mapping unset`). Its `--version` still reports
`0.6.1 contract 0.2.0`, so the pinned invocation-contract token is unchanged.

## Requirement

1. Bump the composition fixture CLI pin `itr` from `v0.6.0` to `v0.6.1`; update
   the cli-tools role assertion.
2. Targeted cli-tools/verify tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.132`; tag `v0.1.132`.

## Acceptance

- [x] itr fixture pin `v0.6.1`; contract token stays `0.2.0`.
- [x] Targeted tests + gates green; `v0.1.132` tagged.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.2,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.132 (on main) -> PASS (12 checks)
pytest test_cli_tools_role + TestVerifyVars -> 101 passed
git tag -n1 v0.1.132 ->
  v0.1.132  dotfiles-provision v0.1.132: mirror itr v0.6.1
tag object 21be50df3a1d6d51ad58c82aa5e7e584f5f8aa6d ->
  commit 5843604ee08e23ab7db37609c72daf71f73b637a
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.132`.
CLI pins: itr `v0.6.1`; weg `v0.2.0`, tpr `v0.4.0`, runtime `v0.4.1`
unchanged. itr contract token remains `0.2.0`.
