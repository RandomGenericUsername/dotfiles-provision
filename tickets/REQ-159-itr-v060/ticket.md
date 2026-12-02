---
id: REQ-159
title: "Mirror itr v0.6.0 (opacity placeholder verb)"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-159/
branch: ticket/REQ-159-itr-v060
---

# Mirror itr v0.6.0

`itr v0.6.0` is released (opacity placeholder verb). Its `--version` still
reports `0.6.0 contract 0.2.0`, so the pinned `cli-invocation-contract` token is
unchanged.

## Requirement

1. Bump the composition fixture CLI pin `itr` from `v0.2.0` to `v0.6.0` (the
   engine reads `cli-tools.yaml` at run time; there is no in-role pin list).
2. Update the cli-tools role assertion that pins the itr fixture tag.
3. `make gates-pin`, the targeted cli-tools/verify modules, and
   `make release-preflight TAG=v0.1.127`.
4. Annotated `v0.1.127`; report `installer.pin: v0.1.127` and itr `v0.6.0`.

## Acceptance

- [x] itr fixture pin `v0.6.0`; contract token stays `0.2.0`.
- [x] Targeted tests + gates green.
- [x] Annotated `v0.1.127`.

## Release evidence

```text
make gates-pin -> EXIT=0
  pin-audit: PASS (assets=v1.5.0, contracts=v0.14.0, platform=v1.9.0,
                    apps=7, skins=5, targets=derived, artifacts=2)
  ruff: All checks passed!
  ci-gates-parity: PASS
make release-preflight TAG=v0.1.127 (on main) -> PASS (12 checks)
pytest test_cli_tools_role -> 53 passed
pytest test_verify_role::TestVerifyVars -> 48 passed
git tag -n1 v0.1.127 ->
  v0.1.127  dotfiles-provision v0.1.127: mirror itr v0.6.0
tag object bfed07940eda80b701dc46bc32a7abe21f65c331 ->
  commit 0e0623914edb4c9453fb4b953775f29423b02069
```

Composition pin: `dotfiles/provisioning/installer.pin: v0.1.127`.
CLI pins: itr `v0.6.0`; weg `v0.2.0`, tpr `v0.4.0`, runtime `v0.4.1`
unchanged. itr contract token remains `0.2.0`.
