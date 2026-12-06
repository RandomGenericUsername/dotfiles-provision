# Ticket index

> Counting rule: completeness checks cover item files (`tickets/<id>-<slug>/ticket.md`) only.
> `tickets/_template/` (and any `tickets/_fixtures/`) are excluded from INDEX completeness counting.
> Entry format: link — title | `status` | execution links. Epics add `done/total children done`, done-when, and one nested line per child. Bugs add severity. Spikes add timebox state.

## Active epics

(none)

## Requirements

- [REQ-018-assets-pin-v064/ticket.md](./REQ-018-assets-pin-v064/ticket.md) — Consume dotfiles-assets v0.6.4 (rofi/wlogout roles) | `done` | tag: v0.1.32 | live: rofi follows wallpaper
- [REQ-014-cli-tools-manifest-source/ticket.md](./REQ-014-cli-tools-manifest-source/ticket.md) — `cli_tools`: consume the composition manifest as the single pin source | `done` | tag: v0.1.28 | live: tpr/runtime v0.5.0 installed from manifest
- [REQ-015-assets-pin-v063/ticket.md](./REQ-015-assets-pin-v063/ticket.md) — Consume dotfiles-assets v0.6.3 (semantic-role icon mappings) | `done` | tag: v0.1.29 | live: assets v0.6.3, no colorN
- [REQ-016-retire-csg/ticket.md](./REQ-016-retire-csg/ticket.md) — Retire CSG from provisioning; tpr is the sole palette producer | `done` | tag: v0.1.30 | deployed PIN-0122
- [REQ-017-ags-platform-v040/ticket.md](./REQ-017-ags-platform-v040/ticket.md) — Bump ags-platform pin to v0.4.0 (theme-provider Phase A) | `done` | tag: v0.1.31 | deployed PIN-0123
- [REQ-019-ags-platform-v050/ticket.md](./REQ-019-ags-platform-v050/ticket.md) — Bump ags-platform pin to v0.5.0 (capture-cluster contract) | `done` | tag: v0.1.33 | worktree: .worktrees/REQ-019/ | branch: ticket/REQ-019-ags-platform-v050
- [REQ-020-skin-plane-deploy/ticket.md](./REQ-020-skin-plane-deploy/ticket.md) — Deploy the assets skin plane into the spine and expose the AGS skin pointers | `done` | tag: v0.1.34 | worktree: .worktrees/REQ-020/ | branch: ticket/REQ-020-skin-plane-deploy
- [REQ-021-skins-assets-v011/ticket.md](./REQ-021-skins-assets-v011/ticket.md) — Consume dotfiles-assets v0.11.0 (per-app skin templates) | `done` | tag: v0.1.35 | worktree: .worktrees/REQ-021/ | branch: ticket/REQ-021-skins-assets-v011
- [REQ-022-ags-platform-v08-mirror/ticket.md](./REQ-022-ags-platform-v08-mirror/ticket.md) — Mirror ags-platform v0.8.0 in the engine pins | `done` | tag: v0.1.36 | worktree: .worktrees/REQ-022/ | branch: ticket/REQ-022-ags-platform-v08-mirror
- [REQ-023-appearance-supervision/ticket.md](./REQ-023-appearance-supervision/ticket.md) — Supervise the always-on AGS apps with systemd --user units | `done` | tag: v0.1.37 | worktree: .worktrees/REQ-023/ | branch: ticket/REQ-023-appearance-supervision
- [REQ-024-appearance-v2-mirrors/ticket.md](./REQ-024-appearance-v2-mirrors/ticket.md) — Mirror the dotfiles-v3 appearance v2 tuple in the engine | `done` | tag: v0.1.38 | worktree: .worktrees/REQ-024/ | branch: ticket/REQ-024-appearance-v2-mirrors
- [REQ-025-autostart-always-apps/ticket.md](./REQ-025-autostart-always-apps/ticket.md) — Verify always-on AGS apps by unit ownership, not autostart | `done` | tag: v0.1.39 | worktree: .worktrees/REQ-025/ | branch: ticket/REQ-025-autostart-always-apps
- [REQ-026-assets-v013-terminal/ticket.md](./REQ-026-assets-v013-terminal/ticket.md) — Consume dotfiles-assets v0.13.0 (terminal skin, cleanup layout removal) | `done` | tag: v0.1.40 | worktree: .worktrees/REQ-026/ | branch: ticket/REQ-026-assets-v013-terminal
- [REQ-027-final-app-tags/ticket.md](./REQ-027-final-app-tags/ticket.md) — Pin the final seven-app AGS release tags in the engine fixtures | `done` | tag: v0.1.41 | worktree: .worktrees/REQ-027/ | branch: ticket/REQ-027-final-app-tags
- [REQ-028-platform-v091-mirror/ticket.md](./REQ-028-platform-v091-mirror/ticket.md) — Mirror ags-platform v0.9.1 in the engine pins | `done` | tag: v0.1.42 | worktree: .worktrees/REQ-028/ | branch: ticket/REQ-028-platform-v091-mirror
- [REQ-029-generations-v3-locality/ticket.md](./REQ-029-generations-v3-locality/ticket.md) — Deploy v3 state locality: immutable app tags and stable consumer links | `done` | tag: v0.1.43 | worktree: .worktrees/REQ-029/ | branch: ticket/REQ-029-generations-v3-locality
- [REQ-030-v3-final-mirrors/ticket.md](./REQ-030-v3-final-mirrors/ticket.md) — Mirror the final v3 composition: ags-platform v1.0.0 and v3 app tags | `done` | tag: v0.1.44 | worktree: .worktrees/REQ-030/ | branch: ticket/REQ-030-v3-final-mirrors
- [REQ-031-platform-v101-mirror/ticket.md](./REQ-031-platform-v101-mirror/ticket.md) — Mirror ags-platform v1.0.1 in the engine pins | `done` | tag: v0.1.48 | worktree: .worktrees/REQ-031/ | branch: ticket/REQ-031-platform-v101-mirror
- [REQ-032-app-patch-tags/ticket.md](./REQ-032-app-patch-tags/ticket.md) — Mirror the seven v3 app patch releases in the engine fixtures | `done` | worktree: .worktrees/REQ-032/ | branch: ticket/REQ-032-app-patch-tags | tag: v0.1.49
- [REQ-033-skin-wlogout/ticket.md](./REQ-033-skin-wlogout/ticket.md) — Provision the wlogout appearance consumer link (SKIN-WLOGOUT slice) | `done` | worktree: .worktrees/REQ-033/ | branch: ticket/REQ-033-skin-wlogout | tag: v0.1.50
- [REQ-034-host-defaults-mirrors/ticket.md](./REQ-034-host-defaults-mirrors/ticket.md) — Mirror contracts v0.9.0 and assets v0.15.0 for the host-defaults cutover | `done` | worktree: .worktrees/REQ-034/ | branch: ticket/REQ-034-host-defaults-mirrors | tag: v0.1.51
- [REQ-035-assets-v0151/ticket.md](./REQ-035-assets-v0151/ticket.md) — Mirror dotfiles-assets v0.15.1 (wlogout static ownership fix) | `done` | worktree: .worktrees/REQ-035/ | branch: ticket/REQ-035-assets-v0151 | tag: v0.1.53
- [REQ-036-assets-v0152-pin/ticket.md](./REQ-036-assets-v0152-pin/ticket.md) — Mirror dotfiles-assets v0.15.2 and add the local pin-only gate lane | `done` | worktree: .worktrees/REQ-036/ | branch: ticket/REQ-036-assets-v0152-pin | tag: v0.1.56
- [REQ-039-skin-consumer-phase0/ticket.md](./REQ-039-skin-consumer-phase0/ticket.md) — Phase 0 hardening for the skin consumer plane (pin-audit + wlogout fallback) | `done` | worktree: .worktrees/REQ-039/ | branch: ticket/REQ-039-skin-consumer-phase0 | tag: v0.1.59
- [REQ-040-skin-consumer-phase3a4/ticket.md](./REQ-040-skin-consumer-phase3a4/ticket.md) — Phase 3A-4 format-aware skin consumers (GTK3/GTK4/rofi links + imports) | `done` | worktree: .worktrees/REQ-040/ | branch: ticket/REQ-040-skin-consumer-phase3a4 | tag: v0.1.60
- [REQ-041-host-rectangle-radii-pin/ticket.md](./REQ-041-host-rectangle-radii-pin/ticket.md) — Mirror contracts v0.11.0 and assets v0.18.0 (host rectangle radii) | `done` | worktree: .worktrees/REQ-041/ | branch: ticket/REQ-041-host-rectangle-radii-pin | tag: v0.1.61
- [REQ-042-assets-v0181-pin/ticket.md](./REQ-042-assets-v0181-pin/ticket.md) — Mirror dotfiles-assets v0.18.1 (rofi generated appearance last) | `done` | worktree: .worktrees/REQ-042/ | branch: ticket/REQ-042-assets-v0181-pin | tag: v0.1.62
- [REQ-043-window-kitty-platform-mirror/ticket.md](./REQ-043-window-kitty-platform-mirror/ticket.md) — Mirror contracts v0.12.0, assets v0.19.0, platform v1.1.0 and bar v0.6.2 (window role + kitty conf) | `done` | worktree: .worktrees/REQ-043/ | branch: ticket/REQ-043-window-kitty-platform-mirror | tag: v0.1.63
- [REQ-044-app-parity-inventory-pin/ticket.md](./REQ-044-app-parity-inventory-pin/ticket.md) — Mirror the parity app releases in the engine final inventory (bar v0.6.4; v0.6.3 is sound-panel) | `done` | worktree: .worktrees/REQ-044/ | branch: ticket/REQ-044-app-parity-inventory-pin | tag: v0.1.64
- [REQ-046-evolution-secret-service/ticket.md](./REQ-046-evolution-secret-service/ticket.md) — Provision Evolution + gnome-keyring (secret service) as first-class installs | `done` | worktree: .worktrees/REQ-046/ | branch: ticket/REQ-046-evolution-secret-service | tag: v0.1.84
- [REQ-047-gloview-abi-resilience/ticket.md](./REQ-047-gloview-abi-resilience/ticket.md) — Own GloView activation with an observable systemd user oneshot | `done` | worktree: .worktrees/REQ-047/ | branch: ticket/REQ-047-gloview-abi-resilience | tag: v0.1.88 | assets: v0.21.5
- [REQ-054-gate-diff-mode/ticket.md](./REQ-054-gate-diff-mode/ticket.md) — Add a fail-closed diff/dev gate for changed-file feedback | `done` | worktree: .worktrees/REQ-054/ | branch: ticket/REQ-054-gate-diff-mode
- [REQ-055-gate-latency-phase2/ticket.md](./REQ-055-gate-latency-phase2/ticket.md) — Add release preflight + CI sharding/slow-test support | `done` | worktree: .worktrees/REQ-055/ | branch: ticket/REQ-055-gate-latency-phase2
- [REQ-056-hermetic-sharding/ticket.md](./REQ-056-hermetic-sharding/ticket.md) — Shard the hermetic CI gate | `done` | worktree: .worktrees/REQ-056/ | branch: ticket/REQ-056-hermetic-sharding
- [REQ-057-neovim-package-map/ticket.md](./REQ-057-neovim-package-map/ticket.md) — Provision the Neovim binary: map `neovim` in both group_vars and add `nvim` to the PATH verify gate | `done` | lane 2 | worktree: .worktrees/REQ-057/ | branch: ticket/REQ-057-neovim-package-map | tag: v0.1.89 | assets: v0.21.6 | released; no host apply
- [REQ-058-nvim-stale-prune/ticket.md](./REQ-058-nvim-stale-prune/ticket.md) — Prune the seven pre-LazyVim nvim files that a directory copy leaves behind | `done` | lane 2 | worktree: .worktrees/REQ-058/ | branch: ticket/REQ-058-nvim-stale-prune | tag: v0.1.90
- [REQ-059-nvim-lock-pin/ticket.md](./REQ-059-nvim-lock-pin/ticket.md) — Mirror assets v0.21.7 (resolved LazyVim lock) | `done` | lane 2 | worktree: .worktrees/REQ-059/ | branch: ticket/REQ-059-nvim-lock-pin | tag: v0.1.91 | assets: v0.21.7

- [REQ-060-nvim-palette-link/ticket.md](./REQ-060-nvim-palette-link/ticket.md) — Expose the Neovim palette link (optional consumer) | `done` | lane 2 | worktree: .worktrees/REQ-060/ | branch: ticket/REQ-060-nvim-palette-link | tag: v0.1.92 | assets: v0.21.8

- [REQ-061-nvim-reload-assets-pin/ticket.md](./REQ-061-nvim-reload-assets-pin/ticket.md) — Mirror assets v0.21.9 (live Neovim palette reload) | `done` | lane 2 | worktree: .worktrees/REQ-061/ | branch: ticket/REQ-061-nvim-reload-assets-pin | tag: v0.1.93 | assets: v0.21.9
- [REQ-062-nvim-appearance-link/ticket.md](./REQ-062-nvim-appearance-link/ticket.md) — Expose the Neovim appearance tokens link (required consumer) | `done` | lane 2 | worktree: .worktrees/REQ-062/ | branch: ticket/REQ-062-nvim-appearance-link | tag: v0.1.94 | assets: v0.22.0

- [REQ-063-assets-v0221-pin/ticket.md](./REQ-063-assets-v0221-pin/ticket.md) — Mirror assets v0.22.1 (absolute Neovim line numbers) | `done` | lane 2 | worktree: .worktrees/REQ-063/ | branch: ticket/REQ-063-assets-v0221-pin | tag: v0.1.95 | assets: v0.22.1
## Bugs

- [BUG-012-v0150-skins-contract-tag/ticket.md](./BUG-012-v0150-skins-contract-tag/ticket.md) — Verify rejects the assets v0.15.0 skins envelope because it still expects contracts v0.7.0 | severity: high | `done` | worktree .worktrees/BUG-012, branch ticket/BUG-012-v0150-skins-contract-tag | tag: v0.1.52
- [BUG-013-derive-icon-group-dirs/ticket.md](./BUG-013-derive-icon-group-dirs/ticket.md) — verify hand-lists icon group dirs and fails on the v1.5.0 media merge | severity: high | `done` | worktree .worktrees/REQ-158, branch ticket/REQ-158-derive-icon-group-dirs | tag: v0.1.126
- [BUG-011-verify-consumer-link-assert-render/ticket.md](./BUG-011-verify-consumer-link-assert-render/ticket.md) — verify consumer-link assert reads `path`/`target` off a registered result dict and fails argument finalization | severity: high | `done` | worktree .worktrees/BUG-011, branch ticket/BUG-011-verify-consumer-link-assert-render | tag: v0.1.47
- [BUG-010-v3-seed-idempotent-tag-sweep/ticket.md](./BUG-010-v3-seed-idempotent-tag-sweep/ticket.md) — v3 cutover fails an idempotent seed and leaves runtime artifacts in historical app tags | severity: high | `done` | worktree .worktrees/BUG-010, branch ticket/BUG-010-v3-seed-idempotent-tag-sweep | tag: v0.1.46
- [BUG-009-unit-cutover-stop-start/ticket.md](./BUG-009-unit-cutover-stop-start/ticket.md) — v3 cutover leaves always-on AGS units on the previous tag (state: started is a no-op) | severity: high | `done` | worktree .worktrees/BUG-009, branch ticket/BUG-009-unit-cutover-stop-start | tag: v0.1.45
- [BUG-003-consume-ags-apps-v042/ticket.md](./BUG-003-consume-ags-apps-v042/ticket.md) — consume ags-apps v0.4.2 (color thumbnails) + release v0.1.12 | severity: low | `done` | worktree .worktrees/BUG-003, branch ticket/BUG-003-consume-ags-apps-v042
- [BUG-004-sddm-wayland-greeter/ticket.md](./BUG-004-sddm-wayland-greeter/ticket.md) — SDDM Wayland greeter has no compositor (90 s session bounce) | severity: high | `done` | worktree .worktrees/BUG-004, branch ticket/BUG-004-sddm-wayland-greeter | tag: v0.1.13
- [BUG-005-sddm-logout-greeter-crash/ticket.md](./BUG-005-sddm-logout-greeter-crash/ticket.md) — Logout leaves a black VT; sddm-helper exits 1 and the greeter never restarts (5-login acceptance blocked) | severity: high | `done` | worktree .worktrees/BUG-005, branch ticket/BUG-005-sddm-logout-greeter-crash | resolved in assets v0.6.1 (engine v0.1.16, PIN-0115); 3/5 formal acceptance, user-waived
- [BUG-006-rofi-post-bootstrap-colors](./BUG-006-rofi-post-bootstrap-colors/ticket.md) — Rofi cannot launch after bootstrap until the first wallpaper set creates colors.rasi | severity: high | `done` | tag: v0.1.27
- [BUG-008-runtime-seed-producer-env](./BUG-008-runtime-seed-producer-env/ticket.md) — runtime-seed ignores the configured palette producer (single/double underscore mismatch) | severity: high | `done` | tag: v0.1.27
- [BUG-007-tpr-native-provisioning](./BUG-007-tpr-native-provisioning/ticket.md) — tpr native engine is not provisioned: bootstrap is green, first tpr wallpaper set fails | severity: high | `done` | tag: v0.1.27 | decided: container mode

## Requirements

- [REQ-010-tpr-producer-support](./REQ-010-tpr-producer-support/ticket.md) — Support tpr as a palette producer (pin + roles + verify) | `in-progress` | worktree: .worktrees/REQ-010/ | branch: ticket/REQ-010-tpr-producer-support

## Requirements

- [REQ-011-tpr-v020-pin](./REQ-011-tpr-v020-pin/ticket.md) — Pin theme-producer v0.4.0 | `done` | tag: v0.1.25

## Requirements

- [REQ-012-runtime-v040-pin](./REQ-012-runtime-v040-pin/ticket.md) — Pin dotfiles-runtime v0.4.0 (producer seam) | `done` | tag: v0.1.26

## Ops tasks

- [OPS-001-bootstrap-order-tpr-path](./OPS-001-bootstrap-order-tpr-path/ticket.md) — Fix bootstrap order and the tpr checkout path | `done` | worktree none, branch main | tag: v0.1.24
- [OPS-002-index-status-sync](./OPS-002-index-status-sync/ticket.md) — Sync REQ-016/REQ-017 INDEX status with their shipped tags | `done` | worktree: .worktrees/OPS-002/ | branch: ticket/OPS-002-index-status-sync

## Spikes

(none)

## Tasks

(none)

## Done (links only, newest last)

- [REQ-001-repo-birth](./REQ-001-repo-birth/ticket.md) — Birth the dotfiles-provision engine (mu-strict) with the composition seam and v0.1.0 | `done` | openspec: repo-birth (validated strictly)
- [REQ-002-runtime-repo-pin](./REQ-002-runtime-repo-pin/ticket.md) — Consume `dotfiles-runtime` as a pinned repo (engine v0.1.7) | `done` | openspec: runtime-repo-pin | tag: v0.1.7
- [REQ-003-power-options-bt](./REQ-003-power-options-bt/ticket.md) — Keep Bluetooth enabled across power-options profiles | `done` | openspec: power-options-bt | tag: v0.1.11
- [BUG-001-runtime-seed-installed](./BUG-001-runtime-seed-installed/ticket.md) — `runtime-seed` invokes the deleted composition `src/runtime` | `done` | openspec: runtime-seed-installed | tag: v0.1.8
- [BUG-002-group-vars-wheel](./BUG-002-group-vars-wheel/ticket.md) — Installed engine wheel drops `inventory/group_vars` | `done` | openspec: group-vars-wheel | tag: v0.1.9
- [REQ-005-consume-ags-apps-v043](./REQ-005-consume-ags-apps-v043/ticket.md) — Consume ags-apps v0.4.3 (selector collapses on Apply) + release v0.1.14 | `done` | openspec: none | tag: v0.1.14
- [REQ-006-mirror-runtime-v020](./REQ-006-mirror-runtime-v020/ticket.md) — Mirror runtime v0.2.0 in verify + release v0.1.15 | `done` | openspec: none | tag: v0.1.15
- [REQ-007-consume-assets-v061-runtime-v022](./REQ-007-consume-assets-v061-runtime-v022/ticket.md) — Consume assets v0.6.1 + runtime v0.2.2 in one pin release (engine v0.1.16) | `done` | openspec: none | tag: v0.1.16
- [REQ-009-consume-csg-v021-runtime-v023](./REQ-009-consume-csg-v021-runtime-v023/ticket.md) — Consume csg v0.2.1 + runtime v0.2.3 in one pin release (engine v0.1.17) | `done` | openspec: none | tag: v0.1.17
- [REQ-008-ags-app-install-topology](./REQ-008-ags-app-install-topology/ticket.md) — Generic per-app AGS install topology and one-owner cutover | `done` | worktree .worktrees/REQ-008, branch ticket/REQ-008-ags-app-install-topology | tags: v0.1.18 (topology), v0.1.19 (adoption tuple)
- [REQ-037-assets-v0153/ticket.md](./REQ-037-assets-v0153/ticket.md) — Mirror dotfiles-assets v0.15.3 (wlogout card-state correctness) | `done` | worktree: .worktrees/REQ-037/ | branch: ticket/REQ-037-assets-v0153 | tag: v0.1.57
- [REQ-038-assets-v0160/ticket.md](./REQ-038-assets-v0160/ticket.md) — Mirror dotfiles-assets v0.16.0 (terminal-host skin) | `done` | worktree: .worktrees/REQ-038/ | branch: ticket/REQ-038-assets-v0160 | tag: v0.1.58
- [REQ-039-skin-consumer-phase0/ticket.md](./REQ-039-skin-consumer-phase0/ticket.md) — Phase 0 hardening for the skin consumer plane (pin-audit + wlogout fallback) | `done` | worktree: .worktrees/REQ-039/ | branch: ticket/REQ-039-skin-consumer-phase0 | tag: v0.1.59
- [REQ-045-assets-v0200-pin/ticket.md](./REQ-045-assets-v0200-pin/ticket.md) — Mirror dotfiles-assets v0.20.0 (sound panel paint) | `done` | tag: v0.1.65 | worktree: .worktrees/REQ-045/ | branch: ticket/REQ-045-assets-v0200-pin
- [REQ-049-sound-panel-qa/ticket.md](./REQ-049-sound-panel-qa/ticket.md) — Mirror assets v0.20.1 and bar v0.6.5 (sound panel QA) | `done` | tag: v0.1.66 | worktree: .worktrees/REQ-049/ | branch: ticket/REQ-049-sound-panel-qa
- [REQ-066-assets-v0224/ticket.md](./REQ-066-assets-v0224/ticket.md) — Mirror dotfiles-assets v0.22.4 (clipboard overlay paint-only skin) | `done` | tag: v0.1.98 | worktree: .worktrees/REQ-066/ | branch: ticket/REQ-066-assets-v0224
- [REQ-067-assets-v0225/ticket.md](./REQ-067-assets-v0225/ticket.md) — Mirror dotfiles-assets v0.22.5 (Wi-Fi + Bluetooth overlay skins) | `in-progress` | worktree: .worktrees/REQ-067-assets-v0225/ | branch: ticket/REQ-067-assets-v0225 | tag: pending
- [REQ-068-assets-v0226/ticket.md](./REQ-068-assets-v0226/ticket.md) — Mirror dotfiles-assets v0.22.6 (neutral Bluetooth full-signal badge) | `in-progress` | tag: pending
- [REQ-069-bar-v0636/ticket.md](./REQ-069-bar-v0636/ticket.md) — Pin ags-bar v0.6.36 (bare Bluetooth header glyph) | `in-progress` | tag: pending
- [REQ-070-bar-v0637/ticket.md](./REQ-070-bar-v0637/ticket.md) — Pin ags-bar v0.6.37 (skin-tinted bare Bluetooth header) | `in-progress` | tag: pending
- [REQ-071-assets-v100/ticket.md](./REQ-071-assets-v100/ticket.md) — Mirror dotfiles-assets v1.0.0 (icons schema_major 2 corpus release) | `done` | worktree: .worktrees/REQ-071/ | branch: ticket/REQ-071-assets-v100 | tag: v0.1.103
- [REQ-072-contracts-v0140/ticket.md](./REQ-072-contracts-v0140/ticket.md) — Mirror contracts v0.14.0 (additive surface.overlay) | `done` | worktree: .worktrees/REQ-072/ | branch: ticket/REQ-072-contracts-v0140 | tag: v0.1.104
- [REQ-073-platform-v130-mirror/ticket.md](./REQ-073-platform-v130-mirror/ticket.md) — Mirror ags-platform v1.3.0 (surface-aware icon chain, schemaVersion 2) | `done` | worktree: .worktrees/REQ-073/ | branch: ticket/REQ-073-platform-v130-mirror | tag: v0.1.105
- [REQ-074-final-mirrors/ticket.md](./REQ-074-final-mirrors/ticket.md) — Mirror ags-platform v1.4.1 and dotfiles-assets v1.2.0 (final pin sweep) | `in-progress` | worktree: .worktrees/REQ-074/ | branch: ticket/REQ-074-final-mirrors | tag: pending
- [REQ-081-assets-v121/ticket.md](./REQ-081-assets-v121/ticket.md) — Mirror dotfiles-assets v1.2.1 (restored skins rules) | `done` | worktree: .worktrees/REQ-081/ | branch: ticket/REQ-081-assets-v121 | tag: v0.1.113
- [REQ-083-platform-v150-mirror/ticket.md](./REQ-083-platform-v150-mirror/ticket.md) — Mirror ags-platform v1.5.0 (shared desktop kit, inert mode) | `done` | worktree: .worktrees/REQ-083/ | branch: ticket/REQ-083-platform-v150-mirror | tag: v0.1.115
- [REQ-088-platform-v160-mirror/ticket.md](./REQ-088-platform-v160-mirror/ticket.md) — Mirror ags-platform v1.6.0 (desktop panel kit, inert mode) | `done` | worktree: .worktrees/REQ-088/ | branch: ticket/REQ-088-platform-v160-mirror | tag: v0.1.120
- [REQ-154-skins-derive-targets](./REQ-154-skins-derive-targets/ticket.md) — Derive the skin CSS target set from apps.yaml + the skin class instead of listing it in verify | `done` | worktree: .worktrees/REQ-154/ | branch: ticket/REQ-154-skins-derive | tag: v0.1.121
- [REQ-155-icon-consumers-projection](./REQ-155-icon-consumers-projection/ticket.md) — Compose icon-consumer declarations and gate `icons.json` / wlogout renders against the corpus | `done` | worktree: .worktrees/REQ-155/ | branch: ticket/REQ-155-icon-corpus-consumers | tag: v0.1.122
- [REQ-156-icon-consumer-manifests](./REQ-156-icon-consumer-manifests/ticket.md) — Compose and validate the per-consumer icon manifests; derive the bench projection | `done` | worktree: .worktrees/REQ-156/ | branch: ticket/REQ-156-icon-consumer-manifests | tag: v0.1.124
- [REQ-157-platform-v190](./REQ-157-platform-v190/ticket.md) — Mirror ags-platform v1.9.0 and the consumer-manifest app generation | `done` | worktree: .worktrees/REQ-157/ | branch: ticket/REQ-157-platform-v190 | tag: v0.1.125
- [REQ-159-itr-v060](./REQ-159-itr-v060/ticket.md) — Mirror itr v0.6.0 (opacity placeholder verb) | `done` | worktree: .worktrees/REQ-159/ | branch: ticket/REQ-159-itr-v060 | tag: v0.1.127
- [REQ-160-json-consumer-projection](./REQ-160-json-consumer-projection/ticket.md) — Emit the JSON consumer projection for the live-apply loop | `done` | worktree: .worktrees/REQ-160/ | branch: ticket/REQ-160-json-consumer-projection | tag: v0.1.128
- [REQ-161-platform-v191](./REQ-161-platform-v191/ticket.md) — Mirror ags-platform v1.9.1 and the consumer-runtime app generation | `done` | worktree: .worktrees/REQ-161/ | branch: ticket/REQ-161-platform-v191 | tag: v0.1.129
- [REQ-162-slot-spot](./REQ-162-slot-spot/ticket.md) — Accept and project the optional slot `spot` field | `done` | worktree: .worktrees/REQ-162/ | branch: ticket/REQ-162-slot-spot | tag: v0.1.130
- [REQ-163-platform-v192](./REQ-163-platform-v192/ticket.md) — Mirror ags-platform v1.9.2 (slot spot field) | `done` | worktree: .worktrees/REQ-163/ | branch: ticket/REQ-163-platform-v192 | tag: v0.1.131
- [REQ-164-itr-v061](./REQ-164-itr-v061/ticket.md) — Mirror itr v0.6.1 (mapping unset) | `done` | worktree: .worktrees/REQ-164/ | branch: ticket/REQ-164-itr-v061 | tag: v0.1.132
- [REQ-165-runtime-v173](./REQ-165-runtime-v173/ticket.md) — Mirror dotfiles-runtime v1.7.3 | `in-progress` | worktree: .worktrees/REQ-165/ | branch: ticket/REQ-165-runtime-v173 | tag: pending
