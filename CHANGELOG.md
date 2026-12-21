## 0.1.140

Mirror `dotfiles-assets v2.1.0` (style_mappings style-level token layer).

Pin-only release. The icons corpus adds the optional group `style_mappings`
layer; `schema_major` stays 3, so the support window is unchanged. The engine's
assets pin mirrors (`assets`, `verify`, and every role that reads the pinned
corpus), the composition fixtures and the pin-parity test move from `v2.0.1` to
`v2.1.0`. Platform and app pins are untouched.

## 0.1.133

Mirror `dotfiles-runtime v1.7.3` (defaults merge + defaults hash).

Pin-only release. The composition fixture `cli-tools.yaml` runtime pin and the
cli-tools/verify assertions move to `v1.7.3`; the runtime's `version` output is
`1.7.3` (the tag without its leading `v`). weg, itr and tpr are untouched.

## 0.1.132

Mirror `itr v0.6.1` (adds `mapping unset`).

Pin-only release. `itr --version` still reports `0.6.1 contract 0.2.0`, so the
pinned `cli-invocation-contract` token is unchanged. Only the composition
fixture `cli-tools.yaml` itr tag and the cli-tools role assertion move from
`v0.6.0` to `v0.6.1`; weg, tpr and the runtime pins are untouched.

## 0.1.131

Mirror `ags-platform v1.9.2` (the slot `spot` field).

Pin-only release. The engine's static platform mirror moves from `v1.9.1` to
`v1.9.2`, which carries the slot `spot` field the composition now pins.
Platform role/verify mirrors, the fixture program-tuple and the platform
unit/pin fixtures/assertions move together. `v1.9.2` still vendors the
`dotfiles-assets v1.5.0` projection (schemaVersion 2, 27 groups, 28173 bytes).
The app generation is unchanged.

## 0.1.130

Accept and project the optional slot `spot` field.

The consumer manifest gains an optional `spot` on slots: slots sharing a value
are modes of one visual place, so the UI groups them.

- `icon_rules.py` accepts `spot` as an optional non-empty string on a slot and
  rejects empty/non-string values naming the consumer and slot id.
- The projection carries it unchanged in both `<id>.yaml` and `<id>.json`
  (the projection is the validated manifest, so it is not dropped).
- Tests cover two slots sharing `spot: network`, the projected YAML/JSON
  values, and empty/integer spot failures.

## 0.1.129

Mirror `ags-platform v1.9.1` and the consumer-runtime app generation.

Pin-only release. Bar `v0.9.1`, notifications `v0.5.5`, clipboard `v0.7.7`,
capture `v0.8.1`, wallpaper-selector `v0.7.1` and icme `v0.18.1` import
`ags-platform/adapters/consumer-runtime`, which first exists in `v1.9.1`; the
engine's static platform mirror was still `v1.9.0`.

- `ags_platform_version` and `verify_ags_platform_version` move to `v1.9.1`.
- The fixture generation moves to bar `v0.9.1`, notifications `v0.5.5`,
  capture `v0.8.1`, clipboard `v0.7.7`, wallpaper-selector `v0.7.1`,
  icme `v0.18.1` (btop-theme-studio stays `v0.5.2`); assets stays `v1.5.0`.
- `verify` gates the `adapters/consumer-runtime.ts` unit file, so a v1.9.0
  unit cannot pass while the app import fails.
- `ags-platform v1.9.1` still vendors the `dotfiles-assets v1.5.0` projection
  (schemaVersion 2, 27 groups, 28173 bytes).

## 0.1.128

Emit the JSON consumer projection for the live-apply loop.

The apps parse JSON; provisioning now writes the same validated manifest as
`<install>/icon-consumers/<id>.json` beside the human `<id>.yaml`.

- `compose` writes both from ONE projection document in a stable key order
  (doc 118 §4 fields, then derived `groups`/`surfaces`): YAML for humans, JSON
  with indent 2 + trailing newline for the apps (`scripts` included). Both are
  pruned/recomposed from the installed tags, so a bench-written JSON is reverted
  on the next provision (repo-authoritative, like the corpus mirror).
- `verify` asserts every derived consumer has both files, that the JSON parses
  to the same document as the YAML (which is validated against the installed
  tag), and that the directory is exactly the derived `.yaml` + `.json` set.
  `icon-consumers` still runs before `verify` in bootstrap, so a stale bench
  JSON is overwritten before the check.
- Tests cover emission/equality and key order, missing/invalid/divergent JSON,
  extra JSON, the set check, and a tampered bench JSON reverted by compose.

## 0.1.127

Mirror `itr v0.6.0` (opacity placeholder verb).

Pin-only release. `itr --version` still reports `0.6.0 contract 0.2.0`, so the
pinned `cli-invocation-contract` token is unchanged. Only the composition
fixture `cli-tools.yaml` itr tag and the cli-tools role assertion move from
`v0.2.0` to `v0.6.0`; weg, tpr and the runtime pins are untouched.

## 0.1.126

Derive the verify icon-group template dirs from the deployed corpus.

Bootstrap failed in `verify` with
`object of type 'dict' has no attribute 'isdir'`. `verify_asset_dirs`
hand-listed `icon-templates/media-transport-panel` and
`icon-templates/capture-tool`; the assets v1.5.0 media merge retired
`media-transport-panel` (the host has `icon-templates/media`), so the stat loop
had no result for that path and the `selectattr('stat.isdir')` count raised.

- `verify_asset_dirs` keeps only the real non-group dirs (`icon-templates`,
  `icon-mappings`, the tpr template catalog). Icon group dirs are now DERIVED:
  verify slurps `<install>/icon-mappings/icons.yaml` and asserts every group has
  `<install>/icon-templates/<group>`, failing naming the missing group. This is
  the one inventory (all 27 v1.5.0 groups), not a second hand list.
- The asset type assert is loop-based
  (`item.stat.isdir | default(false)` / `item.stat.isreg | default(false)`,
  labelled by `item.item`), so a missing path fails with its name instead of
  raising a Jinja attribute error.
- The verify fixture now writes the real v1.5.0 group map and every canonical
  template path; new tests cover the missing group dir, a leftover stale
  `media-transport-panel` dir, a missing non-group dir, the no-hand-list
  invariant, and a real task run over all 27 groups.

## 0.1.125

Mirror `ags-platform v1.9.0` and the consumer-manifest app generation.

Pin-only release. Bar `v0.8.0` and the four app releases import
`ags-platform/ports/consumer-manifest`, which first exists in `v1.9.0`; the
engine's static platform mirror was still `v1.8.2`, so a provisioned bar would
fail its import.

- `ags_platform_version` and `verify_ags_platform_version` move to `v1.9.0`.
- The fixture generation moves to bar `v0.8.0`, notifications `v0.5.4`,
  capture `v0.8.0`, clipboard `v0.7.6`, wallpaper-selector `v0.7.0`,
  icme `v0.17.0` (btop-theme-studio stays `v0.5.2`); assets stays `v1.5.0`.
- `verify` gates the `ports/consumer-manifest.ts` unit file, so a v1.8.2 unit
  cannot pass while the app import fails.
- `ags-platform v1.9.0` vendors the `dotfiles-assets v1.5.0` projection
  (schemaVersion 2, 27 groups), so the corpus projection gate now matches the
  v1.5.0 corpus instead of the v1.4.1 bytes.

## 0.1.124

Compose and validate the per-consumer icon manifests; derive the bench projection.

The tool-side declaration model is replaced by doc 118's authored
`icon-consumer.yaml` per consumer:

- `icon_consumers` reads `icon-consumer.yaml` from every installed app tag
  (`<install>/apps/<installDir>/<tag>/icon-consumer.yaml`) and the optional
  `consumer-registry.json`. A legacy `icon-consumers.yaml` at the tag root is
  ignored with a notice (migrate to the singular manifest).
- `manifests_dir/icon-consumers.yaml` is now the non-AGS manifest source: a
  version-1 list of manifest documents, each with `id` and optional `scripts`
  (`{id, group, variant}`) and no slots/panels.
- The role emits `<install>/icon-consumers/<id>.yaml` as the validated manifest
  verbatim plus derived `groups` and `surfaces` lists. The directory is exactly
  the derived consumer-id set (no hand list) and `verify` re-validates each
  projected file.
- Validation fails the provision naming consumer/id/group/surface: manifest
  shape (version, id, unique slot/panel/element ids, exactly one of
  state/variant, trigger and parent resolution, the standard element catalog,
  no unknown keys), every slot/script group in the corpus, every slot surface
  served, every declared style/variant, and every state/value/condition/action
  name in the app registry. An app that uses a named function without
  `consumer-registry.json` fails naming the app.
- The engine assets mirror and fixtures move to `dotfiles-assets v1.5.0`
  (family corpus: 27 groups / 111 rows, no ink pins). `verify` icon samples
  follow the wifi/ethernet/wifi-status and settings family split. The platform
  mirror stays `ags-platform v1.8.2`; its vendored `icons.json` is still the
  v1.4.1 projection, so the projection gate fails a real provision of the
  v1.8.2 + v1.5.0 tuple until the platform manifest is regenerated (the engine
  fixture uses a matching projection, so the suite is green).

## 0.1.123

Refresh the platform mirror to `v1.8.2` and the bar fixture to `v0.7.1`.

Pin/fixture only — no role behaviour changes. `ags-platform v1.8.2` re-vendors
`icons.json` as the `dotfiles-assets v1.4.1` projection (the canonical
template-path migration changed every row's `template` field), so the
projection gate compares equal again. `ags-bar v0.7.1` carries the same bytes.

## 0.1.122

Compose icon-consumer declarations and gate the corpus projections.

The engine now treats the deployed corpus `<install>/icon-mappings/icons.yaml`
as the only authority for icon groups and their surfaces.

- A new `icon_consumers` role (placed after `ags-apps-units`, before `verify`)
  composes `<install>/icon-consumers/<id>.yaml`, one file per declaration, from
  every installed app tag that ships `icon-consumers.yaml` at its root plus the
  composition's `manifests_dir/icon-consumers.yaml` list (split per consumer).
  It fails the provision when a category's resolved surface
  (`surface ?? context default`) is not served by a group it claims, when a
  declared group is absent from the corpus, when the declaration `surfaces` is
  not the union of the resolved category surfaces, when a flat group is not
  claimed by a category, or when a consumer id repeats — naming the consumer
  id, group and surface.
- `verify` derives the expected consumer-id set from the installed units + the
  composition list (no hand list), asserts the composed directory is exactly
  that set, and re-validates every composed file read-only.
- `verify` asserts the deployed platform unit's `icons.json` is exactly the
  projection of the deployed corpus: groups copied verbatim,
  `schemaVersion: 2`, `json.dumps(indent=2, sort_keys=True)` plus a trailing
  newline (the runtime's `manifest_bytes` wire format). The live
  `current/icons/icons.json` must match too when the icons layer exists. A
  mismatch names the platform and corpus tags (the BUG-003 class).
- `verify` asserts every single-surface `wlogout` group variant `output` exists
  under `<state>/dotfiles/current/icons/` and names the missing rendered file.
- The red icon-schema fixtures are fixed: the consumer support window is
  `icons: 2`, so the assets/verify synthetic checkouts now build
  schema_major 2.
- Pins move to dotfiles-assets `v1.4.1` and ags-platform `v1.8.1`, with the
  consuming app tags bar `v0.7.0`, notifications `v0.5.3`, clipboard `v0.7.5`,
  wallpaper-selector `v0.6.30`, capture `v0.7.4`, icme `v0.16.0` (btop
  unchanged) mirrored in every role var, fixture and pin assertion. A PATCH
  release: the new role is an engine-internal gate, not a consumer contract
  change (the repo's 0.1.x convention has landed new roles as patches).

## 0.1.121

Derive the skin CSS target set instead of listing it in `verify`.

`verify_skins_template_files` was a hand-written list of the ten
`<configDir>.gtk.css.j2` targets (seven AGS apps plus `gtk3`, `gtk4`,
`wlogout`), and `scripts/pin-audit.py` carried the same list again. That made
the engine a second inventory of the composition's `apps.yaml`: adding an app,
or renaming a `configDir`, failed deploy until both lists were edited by hand.

The set is now DERIVED by one rule. Every app in `apps.yaml` yields
`<configDir>.gtk.css.j2`, and the skin class's fixed non-app targets are read
from the deployed `skins/schema.json` `frozen.non_app_targets` (data, not
name-matching). `verify` asserts the derived set equals the deployed
`skins/templates/*.gtk.css.j2` files exactly — no extras, none missing — and
that every app's `configDir` target exists; a failure names both the derived and
the found sets. `pin-audit` now fails if a literal `.gtk.css.j2` list reappears
in the role vars, and the skin-plane fixtures derive their templates from the
app-list fixture, with tests proving an eighth app needs no list edit and that a
missing or extra template still fails.

The assets pin moves `v1.2.1 -> v1.3.0` (the corpus release that replaced
`frozen.required_targets` with `frozen.non_app_targets`), in the `assets` role,
every role's pin mirror, the verify mirror, the fixture manifest/tuple and the
pin assertions. Verify fails with a version-skew message if a deployed schema
predates `frozen.non_app_targets`.

## 0.1.120

Mirror `ags-platform v1.6.0` in the engine pins.

An additive release: v1.6.0 ships the desktop panel kit (ten panel definitions
plus presentational components) under `kit/desktop/` in inert mode. No contract
break — the unit entry point, ports, adapters and `icons.json` are unchanged,
and all nine representative `verify_ags_platform_unit_files` entries still exist
at the tag. The platform pin moves `v1.5.0 -> v1.6.0` in the `ags_platform`
role, the verify mirror, the fixture tuple and the unit pin assertions.

## 0.1.119

Add the GloView unit to the verify fixture.

REQ-071 added the GloView activation contract to verify, but the synthetic
layout never installed the unit/wants link/scripts, leaving the
autostart/verify tests red on main. Test-only change.

## 0.1.118

Update the verify icons fixture to the v2 `@surface` samples.

The synthetic icons cache wrote the pre-v2 bare names while
`verify_icons_samples` now names the schema_major 2 artifacts (REQ-078),
leaving the autostart/verify tests red on main. Test-only change.

## 0.1.117

Add the overlay group to the verify skin-manifest fixture.

The verify skin-manifest check requires every CSS token path, including the
seven `surface.overlay.*` paths added with contracts v0.14.0 (REQ-077). The
synthetic manifests lacked the overlay group, leaving the autostart/verify
tests red on main. Test-only change.

## 0.1.116

Fix the verify fixture's icons `schema_major` (1 -> 2).

The synthetic provisioned layout still wrote `icons/schema.json` with
`schema_major: 1` while verify supports 2 since the AD-12 window moved
(REQ-075), leaving the autostart/verify tests red on main. Test-only change.

## 0.1.115

Mirror `ags-platform v1.5.0` in the engine pins.

An additive release: v1.5.0 ships the shared desktop kit (a descriptor type plus
presentational bar/panel components) under `kit/desktop/` in inert mode. No
contract break — the unit entry point, ports, adapters and `icons.json` are
unchanged, and all nine representative `verify_ags_platform_unit_files` entries
still exist at the tag. The platform pin moves `v1.4.1 -> v1.5.0` in the
`ags_platform` role, the verify mirror, the fixture tuple and the unit pin
assertions.

## 0.1.114

Update the token-path count test for the overlay paths.

REQ-077 added the seven `surface.overlay.*` token paths (65 -> 72) without
updating the unit assertion, so `make gates` was red on main while the
pin-only lane stayed green. The test now asserts 72 and names each overlay
path. Test-only change.

## 0.1.113

Mirror `dotfiles-assets v1.2.1` in the engine pins.

A PATCH re-release of the same `schema_major 2` corpus: v1.2.1 restores the
`v0.22.3`-`v0.22.6` skins rules lost at `v0.23.0`. No schema, path or token
change; the skins plane still vendors contracts `v0.14.0` and the template
class, five skins manifests, ten CSS targets and two artifact templates are
unchanged. The assets tag moves `v1.2.0 -> v1.2.1` in the assets role, the
verify mirror, the seven consuming roles, the fixture manifest/tuple and the
unit pin assertions.

## 0.1.112

Normalise the btop `color_theme` filename in verify.

btop names the theme WITHOUT the `.theme` suffix and appends it while
scanning; the studio now writes `colors.btop`, so the raw-name stat could
never resolve. Verify normalises the selected name to the on-disk filename
before waiting/statting (both forms accepted).

## 0.1.111

Wait for the runtime btop theme repoint before asserting it.

The runtime repoints the btop theme symlinks asynchronously after a generation
commit; the old generation's prune left the spine pointer momentarily broken
and verify raced it. Verify now waits up to 60 s for the selected theme path
to resolve before the stat/assert. No pointer ownership moves: the runtime
still owns the repoint; provisioning just waits for it.

## 0.1.110

Update the verify icon samples to the schema_major 2 artifacts.

The sample list named retired `system-*` rows and bare names for groups that
now serve several surfaces. The runtime renders `<stem>@<surface>.svg` for
multi-surface groups (battery, volume, microphone, bluetooth,
media-transport-panel, brightness, media-*), so the done-criterion failed
although every artifact existed. The samples now name live artifacts only.

## 0.1.109

Allow the `surface.overlay` token paths in the skin-template verify.

contracts v0.14.0 adds the optional `surface.overlay` role and the skins
corpus v1.2.0 ships `ags-wallpaper-selector.gtk.css.j2` using
`{{SKIN_SURFACE_OVERLAY_*}}`. The verify allowlist
(`verify_skins_token_paths`) now lists the seven overlay paths; the manifest
check already tolerates the optional role. The first real provision failed at
the template-placeholder assertion before this.

## 0.1.108

Mirror itr's contract version literally instead of deriving it from the tag.

`verify_itr_contract_version` was derived as the itr tag without its `v`
(`v0.5.0 -> 0.5.0`). That only matched while itr's own pinned
`cli-invocation-contract` equalled its tag (itr v0.2.0). itr v0.5.0 still
pins cli-invocation-contract v0.2.0, so the first real provision failed the
verify gate (`itr --version` reports `0.5.0 contract 0.2.0`). The mirror is
now the literal `0.2.0` with a comment that it is the tool's pinned
contract, not the tag. `weg` and `tpr` are unaffected.

## 0.1.107

Widen the AD-12 icons consumer support window to `schema_major 2`.

`dotfiles-assets v1.2.0` ships the `schema_major 2` icon corpus (typed
`COLOR_*`/`OPACITY_*` token families, `styles` + `surface_styles`). The
consumer that reads it (dotfiles-runtime v1.7.1 + ags-platform v1.4.1) already
speaks schema_major 2, but the engine's support window still accepted only
`icons: 1` and the first real provision failed at the assets role assertion
before the first copy. This release widens `assets_schema_support.icons` and
`verify_assets_schema_support.icons` to `2` - the deliberate MAJOR bump of
the consumer contract the assertion names. Every other class window is
unchanged (`templates: 1`, `desktop: 1`, `skins: 2`).

Pin-only release proof: `gates-pin` + `assets-parity` + `release-preflight`;
the convergence proof is the bootstrap re-run.

## 0.1.106

Final mirror release: `ags-platform v1.4.1` and `dotfiles-assets v1.2.0` move
together for the composition's final pin sweep.

`ags-platform v1.4.1` ships per-surface icon style resolution (`styles` +
`surface_styles`) and a bundled `icons.json` refreshed to the
`dotfiles-assets v1.2.0` corpus. The composition tuple `ags-platform` pin, the
`ags_platform_version` role pin, `verify_ags_platform_version` and the
hardcoded unit-dir/pin/shortcut assertions move to `v1.4.1`.

`dotfiles-assets v1.2.0` carries the `schema_major 2` corpus through the
`v1.1.0` `styles`/`surface_styles` axes, the `v1.1.1` any-served-surface rule
relaxation and the `v1.2.0` serves fixes (every surface brightness/media group
paints on is declared). `assets_pinned_tag`, its verify mirror, every role that
mirrors the assets tag (`btop_config`, `compositor_configs`, `config_copies`,
`display_manager`, `kitty_config`, `wlogout_config`, `zsh_config`), the
composition fixture tuple and its `assets/v1.2.0/` source paths move to
`v1.2.0`. The corpus `schema_major` stays 2 (icons and skins), the skins plane
still vendors contracts `v0.14.0`, and the templates class is unchanged, so no
verify behavior changes. Release metadata is `0.1.106`.

## 0.1.105

Mirror `ags-platform v1.3.0` (the surface-aware icon chain and its
`schemaVersion: 2` `icons.json` projection of the `dotfiles-assets v1.0.0`
corpus). The composition tuple `ags-platform` pin, the `ags_platform_version`
role pin, `verify_ags_platform_version` and the hardcoded unit-dir/pin/shortcut
assertions move to `v1.3.0`; contracts `v0.14.0`, assets `v1.0.0` and the seven
app tags are unchanged. The engine verifies `icons.json` by producer/byte
equality, not by schema version, so no verify behavior changes. Release
metadata is `0.1.105`.

## 0.1.104

Mirror `contracts v0.14.0` (the additive `surface.overlay` role) alongside the
`dotfiles-assets v1.0.0` corpus that vendors it. The composition tuple
`contracts` pin, `verify_generation_contract_tag`,
`verify_skins_expected_contract_tag`, the vendored contract fixture and the
hardcoded assertions move to `v0.14.0`; the required six surface roles and the
seven-path host allowlist are unchanged. Release metadata is `0.1.104`. No
engine behavior change beyond the accepted contract tag.

## 0.1.103

Mirror `dotfiles-assets v1.0.0` (the `schema_major 2` icons corpus release and
the canonical-art collapse). Every active assets pin, the composition fixture,
the pin-audit input and the hardcoded assertions move to `v1.0.0`; release
metadata is `0.1.103`. No engine behavior change. The separate `contracts`
tuple pin (`v0.12.0`) is unchanged.

## 0.1.102

Move the composition/bar fixture to `ags-bar v0.6.37` (skin-tinted bare
Bluetooth header glyph). Assets stay `v0.22.6`; release metadata is `0.1.102`.
No engine behavior change.

## 0.1.101

Move the composition/bar fixture to `ags-bar v0.6.36` (bare Bluetooth header
glyph). Assets stay `v0.22.6`; release metadata is `0.1.101`. No engine
behavior change.

## 0.1.100

Mirror `dotfiles-assets v0.22.6` (neutral Bluetooth full-signal badge). Every
active assets pin, composition fixture, pin-audit entry and assertion moves to
`v0.22.6`; release metadata is `0.1.100`. No engine behavior change.

## 0.1.99

Mirror `dotfiles-assets v0.22.5` (approved Wi-Fi and Bluetooth control-centre
overlay skins). Every active assets pin, composition fixture, pin-audit entry
and hardcoded assertion moves to `v0.22.5`; the bar fixture moves to
`v0.6.35`. Release metadata is `0.1.99`. No engine behavior change.

## 0.1.97

Mirror `dotfiles-assets v0.22.3` (the wallpaper selector's look-frame radius
comes from `surface.control.radius`). Every active assets pin, fixture,
pin-audit entry and hardcoded assertion moves to `v0.22.3`; release metadata is
`0.1.97`. No engine behavior change.

## 0.1.96

Mirror `dotfiles-assets v0.22.2` (paint-only wallpaper selector skin on the
established `surface.panel` role). Every active assets pin, fixture, pin-audit
entry and hardcoded assertion moves to `v0.22.2`; release metadata is `0.1.96`.
No engine behavior change.

## 0.1.95

Mirror `dotfiles-assets v0.22.1` (absolute Neovim line numbers). Every active
assets pin, fixture, pin-audit entry and hardcoded assertion moves to
`v0.22.1`; release metadata is `0.1.95`. No engine behavior change.

## 0.1.94

Mirror `dotfiles-assets v0.22.0` (Neovim skin appearance loader) and expose the
appearance tokens link for Neovim.

- `state_links_consumers` publishes
  `config/nvim/lua/dotfiles-appearance.json -> current/appearance/tokens.json`;
  the required resolve assertion includes it.
- Every active assets pin, fixture, pin-audit entry and hardcoded assertion
  moves to `v0.22.0`; release metadata is `0.1.94`.

## 0.1.93

Mirror `dotfiles-assets v0.21.9` (live Neovim palette reload). Every active
assets pin, fixture, pin-audit entry and hardcoded assertion moves to
`v0.21.9`; release metadata is `0.1.93`. No engine behavior change.

## 0.1.92

Mirror `dotfiles-assets v0.21.8` (LazyVim loads the generated palette) and add
the optional Neovim palette consumer link.

- Every active assets pin, fixture, pin-audit entry and hardcoded assertion
  moves to `v0.21.8`.
- `state_links_optional_consumers` publishes
  `config/nvim/lua/dotfiles-palette.lua -> current/palette/colors.nvim.lua`
  when the runtime artifact exists; the required consumer resolve assertion is
  unchanged.
- Release metadata 0.1.92 (pyproject + `__version__` + uv.lock) and CHANGELOG.

## 0.1.91

Mirror `dotfiles-assets v0.21.7` (the resolved LazyVim plugin lock). No engine
behavior change: every active assets pin, fixture, pin-audit entry and hardcoded
assertion moves to `v0.21.7`; release metadata is `0.1.91`.

## 0.1.90

Prune the retired pre-LazyVim Neovim config files after the config copy.

`ansible.builtin.copy` does not delete files absent from the source, so a host
that had the old hand-rolled `configs/nvim` kept `lua/options.lua` and the six
old `lua/plugins/*.lua` files beside the new LazyVim tree. The new
`lua/config/lazy.lua` imports `plugins`, so those stale specs were loaded as
well. `config_copies` now removes the seven retired paths after the copy
(real-run only; `--check` never mutates).

Assets remain at `v0.21.6`.

## 0.1.89

Provision the Neovim binary and mirror `dotfiles-assets v0.21.6` (LazyVim
nvim config). Plugin installation remains LazyVim/lazy.nvim's job on first
launch; provisioning installs only `nvim` and copies the config.

- Map `neovim: neovim` in both distro group_vars and add `nvim` to
  `verify_system_binaries`.
- Mirror assets **`v0.21.6`** through every role/verify pin, the composition
  fixtures, pin-audit and the hardcoded pin assertions. The corpus shape is
  unchanged; `configs/nvim` is the LazyVim starter plus the committed
  `lazy-lock.json`.
- Release metadata 0.1.89 (pyproject + `__version__` + uv.lock) and CHANGELOG.

## 0.1.88

Sync the composition fixture's `gloview-activate` with the composition fix for
G-4 chronology metadata: expac's install date is `%l` (not `%i`, the
has-install-scriptlet flag) and both dates are read as epoch seconds with
`-t '%s'`. This is a test-fixture parity release; the deployed script comes from
the composition. Assets stay at `v0.21.5`.

## 0.1.87

Fix the second GloView `verify` assertion found by applying `v0.1.86`: the unit
template's explanatory comment names `gloview-rebuild`, so a naive
`'gloview-rebuild' not in unit` check failed a correct unit. The gate now
rejects only an `ExecStart=` line that runs the helper. No behavior change.

## 0.1.86

Fix the GloView `verify` assertion found by the first full apply of `v0.1.85`.
The installed unit writes `ExecStart="{{ bin }}/gloview-activate"` (quoted), but
verify compared it to the unquoted path and failed the bootstrap's hard verify
leg. The assertion now expects the quoted form, matching the template and the
unit test. No behavior change; assets stay at `v0.21.5`.

## 0.1.85

GloView ABI-resilience release: activation is now an observable systemd user
oneshot and the engine's `verify` gate asserts the deployed unit. Assets pin
moves to **`v0.21.5`** (GloView is optional: no autostart launch and no dead
`hyprctl gloview…` binds/gestures when the plugin is missing or ABI-stale).
Bar `v0.6.34`, platform `v1.2.0`, contracts `v0.12.0` and runtime ownership are
unchanged.

- `gloview_plugin` installs `dotfiles-gloview.service` (user scope,
  `Type=oneshot`, `RemainAfterExit=yes`) ordered after
  `graphical-session.target` and `dotfiles-ags-notifications.service`, and the
  interactive `gloview-rebuild` helper (0755, user-run; never the unit's
  `ExecStart`). The unit starts only inside an active graphical session and
  falls back to the graphical-session wants link on a manager-less host.
- `verify` now gates the static activation contract: the unit file and enabled
  link exist, `ExecStart` names the installed `gloview-activate`, the
  `After=`/`WantedBy=` ordering is present, and `gloview-rebuild` is installed
  executable. Live load/ABI/notification state stays the unit's own job.
- Mirror assets `v0.21.5` through every role/verify pin and the composition
  fixture; the composition-owned activator/rebuild scripts are the fixture
  copies tested by `test_gloview_units.py`.
- The notification names `yay -S --rebuild gloview-git` and the relog step; no
  `sudo`/`yay`/`pacman`/network call exists in the unit or activator. A
  clickable notification action is not implemented (documented residual).

## 0.1.84

Evolution + secret-service release: provision **Evolution** and
**gnome-keyring** as first-class packages and gate their runtime surfaces in
`verify`. Engine pins (bar `v0.6.34`, assets `v0.21.5`, platform `v1.2.0`,
contracts `v0.12.0`) and runtime ownership are unchanged.

- Map the logical keys `evolution` and `gnome-keyring` in both
  `ansible/inventory/group_vars/arch.yml` and `debian-family.yml`. Evolution's
  OAuth tokens are stored through libsecret; gnome-keyring provides
  `org.freedesktop.secrets`. Thunderbird stays installed.
- `verify` now gates the `evolution` and `gnome-keyring-daemon` PATH binaries
  and asserts the read-only presence of
  `/usr/share/dbus-1/services/org.freedesktop.secrets.service` (the D-Bus
  activation file libsecret starts on first use), failing with a packages-role
  pointer. No autostart/PAM edits and no secret writes.
- Mirror both entries in the composition fixture package list and lock the
  logical keys in the scaffold/manifest/verify tests. The browser OAuth consent
  and keyring unlock remain user acceptance steps.

## 0.1.83

Pin release for bar **`v0.6.34`** (focused-tab/app-level Mixer; display-only
position clock, long-label caps, fixed transport zones) and assets
**`v0.21.5`** (paint-only `ags` skin boundary: app-owned layout/components/
artwork/live dot; no layout in the skin). Platform `v1.2.0` and contracts
`v0.12.0` are unchanged.

## 0.1.82

Follow-up pin release for bar **`v0.6.21`** (distinct PipeWire stream identity
and MPRIS player join). Assets `v0.21.3`, platform `v1.2.0` and contracts
`v0.12.0` are unchanged.

## 0.1.81

Follow-up pin release for bar **`v0.6.20`** (reliable visible seek progress and
refreshPosition/model propagation). Assets `v0.21.3`, platform `v1.2.0` and
contracts `v0.12.0` are unchanged.

## 0.1.80

Follow-up pin release for bar **`v0.6.19`** (per-player dedupe/filtering and
per-stream Mixer detail). Assets `v0.21.3`, platform `v1.2.0` and contracts
`v0.12.0` are unchanged.

## 0.1.79

Follow-up pin release for bar **`v0.6.18`** (remove unsupported GTK CSS
`max-width`/`max-height`; identity labels use `maxWidthChars`; switch keeps
42x24 requests). Assets `v0.21.3`, platform `v1.2.0` and contracts `v0.12.0`
are unchanged.

## 0.1.78

Follow-up pin release for bar **`v0.6.17`** (bare app-owned artwork, MPRIS
Identity/DesktopEntry app resolution, per-player Playing pages/Players rows)
and assets **`v0.21.3`** (no skin artwork tile paint, per-player identity text).
Platform `v1.2.0`, contracts `v0.12.0` and runtime ownership are unchanged.

## 0.1.77

Follow-up pin release for bar **`v0.6.16`** (footer copy removal, shared
Output/Input label, 42x24 settings switch) and assets **`v0.21.2`** (shared
label, footer selector cleanup). Platform `v1.2.0`, contracts `v0.12.0` and
runtime ownership are unchanged.

## 0.1.76

Follow-up pin release for bar **`v0.6.15`** (strip centering, shuffle-off
opacity) and assets **`v0.21.1`** (50% shuffle-off art). Platform `v1.2.0`,
contracts `v0.12.0` and runtime ownership are unchanged.

## 0.1.75

Follow-up pin release for bar **`v0.6.14`** (layer-shell window natural-height
recalc on Input collapse; live metrics). Assets `v0.21.0`, platform `v1.2.0`,
contracts `v0.12.0` and runtime ownership are unchanged.

## 0.1.74

Follow-up pin release for bar **`v0.6.13`** (Input body conditionally mounted;
collapse no longer retains the expanded height). Assets `v0.21.0`, platform
`v1.2.0`, contracts `v0.12.0` and runtime ownership are unchanged.

## 0.1.73

Follow-up pin release for bar **`v0.6.12`** (Input collapse fit on visibility
and a 250 ms post-layout pass). Assets `v0.21.0`, platform `v1.2.0`,
contracts `v0.12.0` and runtime ownership are unchanged.

## 0.1.72

Follow-up pin release for bar **`v0.6.11`**, which restores the content-sized
Input collapse after the revealer regression. Assets `v0.21.0`, platform
`v1.2.0`, contracts `v0.12.0` and runtime ownership are unchanged. Uses
`gates-pin`; no apply.

## 0.1.71

Sound-panel round two: bar **`v0.6.10`**, assets **`v0.21.0`** and platform
**`v1.2.0`**. Assets adds the owner's `media-controls` and settings-panel gear;
the platform registry manifest carries the new groups. Engine behavior and
contracts `v0.12.0` are unchanged. Uses `gates-pin`; no apply.

## 0.1.70

Follow-up pin release: bar **`v0.6.9`** adds the debug-only `tray-open`
request used to measure the tray radius. Assets `v0.20.2`, contracts
`v0.12.0`, platform `v1.1.0` and runtime ownership are unchanged. Uses
`gates-pin`; no behavior or schema change.

## 0.1.69

Follow-up pin release: assets **`v0.20.2`** (removes the dead
`.audio-hero-note` selector) and bar **`v0.6.8`** (muted value dim; spawned
settings/tray outer radius owned by the skin surface). Contracts `v0.12.0`,
platform `v1.1.0`, runtime ownership and the other six app tags are unchanged.
Uses `gates-pin`; no behavior or schema change.

## 0.1.68

Follow-up pin release: bar **`v0.6.7`** applies the resolved artwork to the
Playing pages (the overlay previously mapped only the Mixer rows). Assets
`v0.20.1`, contracts `v0.12.0`, platform `v1.1.0` and runtime ownership are
unchanged. Uses `gates-pin`; no behavior or schema change.

## 0.1.67

Follow-up pin release: bar **`v0.6.6`** fixes the live sound-panel QA leftovers
(Gio artwork-cache directory creation and Output header alignment). Assets
`v0.20.1`, contracts `v0.12.0`, platform `v1.1.0` and runtime ownership are
unchanged. Uses `gates-pin`; no behavior or schema change.

## 0.1.66

QA release: mirror `dotfiles-assets v0.20.1` (bare icon-only sound controls,
thumbnail styles) and bar **`v0.6.5`** (sound panel QA). Contracts `v0.12.0`,
platform `v1.1.0` and runtime ownership are unchanged. Uses `gates-pin`; no
behavior or schema change.

- Move every engine `*_assets_pinned_tag` mirror, `verify_assets_pinned_tag`,
  the composition fixtures and the hardcoded pin assertions to assets
  `v0.20.1`; the skin envelope is unchanged (five manifests, twelve
  templates, rofi/rasi + kitty/conf).
- Move the app inventory mirror to bar `v0.6.5`; the other six app tags are
  unchanged.
- No apply, runtime/assets/composition/app edits or live state writes.

## 0.1.65

Assets paint release: mirror `dotfiles-assets v0.20.0` (REQ-028 sound-panel
paint in the `ags.gtk.css.j2` target). Contracts `v0.12.0`, platform `v1.1.0`,
runtime ownership and the app inventory (bar `v0.6.4`) are unchanged. Uses
`gates-pin`; no behavior or schema change.

- Move every engine `*_assets_pinned_tag` mirror, `verify_assets_pinned_tag`,
  the composition fixture (`assets.yaml`, `program-tuple.yaml`) and the
  hardcoded pin assertions to assets **`v0.20.0`**. The schema/template
  envelope is unchanged: five manifests, twelve templates (ten CSS targets
  plus the rofi/rasi and kitty/conf artifacts).
- `v0.20.0` adds the sound surface classes (panel/card/cell/control/pill,
  state and ink/type) to the existing `ags` target; the engine only re-pins
  the corpus. No apply, runtime/assets/composition/app edits or live state
  writes.

## 0.1.64

Pin-only release: move the engine's final app inventory to the parity app
releases. Contracts `v0.12.0`, assets `v0.19.0`, platform `v1.1.0` and runtime
ownership are unchanged. Uses `gates-pin`; no behavior or schema change.

- Move every app-tag mirror to bar **`v0.6.4`**, notifications **`v0.5.2`**,
  capture **`v0.7.2`**, clipboard **`v0.6.2`** and
  wallpaper-selector/icme/btop-theme-studio **`v0.5.2`** in the all-standalone
  fixture, the composition fixture `apps.yaml`, the hardcoded app-tag test
  assertions and `scripts/pin-audit.py`. Bar `v0.6.3` is the sound-panel
  release; the final inventory pins its successor `v0.6.4`.
- Add `SUPERSEDED.md`: engine tags `v0.1.54` and `v0.1.55` are immutable
  mistakes and must not be used; `v0.1.56+`/`v0.1.64` are authoritative. This
  is documentation only. No apply, runtime/assets/composition/app edits or
  live state writes.

## 0.1.63

Window-role release: mirror `contracts v0.12.0` (required `surface.window`
role and unitless opacity), `dotfiles-assets v0.19.0` (window groups in every
skin, kitty `conf` artifact), `ags-platform v1.1.0` and `ags-bar v0.6.2`.
Runtime stays composition-owned: this engine has no runtime pin to move, and
the other six app tags are unchanged.

- Move every engine `*_assets_pinned_tag` mirror, the composition fixture
  (`assets.yaml`, `program-tuple.yaml`) and the app-list fixture to assets
  `v0.19.0`; move `verify_generation_contract_tag` /
  `verify_skins_expected_contract_tag` to contracts `v0.12.0` and the platform
  mirror to `v1.1.0`. Only the bar app tag moves (`v0.6.1` → `v0.6.2`).
- Vendor the contracts `v0.12.0` generation/appearance schemas and window host
  fixtures with refreshed PIN digests.
- Verify accepts the required eight-token `surface.window` group (including a
  unitless `[0,1]` opacity) and generation `host.defaults` window
  radius/border-width alongside the panel/card/control/cell paths. The deployed
  skin envelope is five manifests, twelve templates (ten CSS targets plus
  `kitty.conf.j2` and `rofi.rasi.j2`) and artifacts `kitty:conf` + `rofi:rasi`.
- Provision the kitty generated-appearance consumer: the static rendered
  `kitty.conf` imports `colors.kitty` first, `appearance.conf` second and
  `local.conf` last (keeping `auto_reload_config -1`), and the stable link
  `config/kitty/appearance.conf -> state/current/appearance/kitty.conf` is
  created post-seed and asserted with the other stable consumer links. Verify
  also parses the import order and requires the generated conf to exist.
- `scripts/pin-audit.py` keeps the released skin plane fail-closed over the
  expanded artifact set. Full gates plus assets parity were run; no apply,
  runtime/assets/composition/app edits or live state writes.

## 0.1.62

Pin-only release: mirror `dotfiles-assets v0.18.1` (the rofi generated
appearance import-order fix). Contracts stay `v0.11.0`; uses `gates-pin`, with
no behavior or schema change.

- Move every engine `*_assets_pinned_tag` mirror plus the composition fixture
  (`assets.yaml`, `program-tuple.yaml`) to assets `v0.18.1`.
- Keep `scripts/pin-audit.py` fail-closed over the unchanged skin envelope:
  five manifests, ten CSS targets and the rofi `rasi` artifact.
- `v0.18.1` fixes the static rofi launcher config to import the generated
  `appearance.rasi` last, so the collected panel/card/control/cell radii win
  over the static fallback. The engine only re-pins the corpus; no apply,
  runtime/assets/composition/app edits or live state writes.

## 0.1.61

Pin-only release: mirror `dotfiles-assets v0.18.0` (host rectangle radii) and
contracts `v0.11.0`. Uses `gates-pin`; no behavior or schema change.

- Move every engine `*_assets_pinned_tag` mirror plus the composition fixture
  (`assets.yaml`, `program-tuple.yaml`) to assets `v0.18.0`, and move
  `verify_generation_contract_tag` / `verify_skins_expected_contract_tag` to
  contracts `v0.11.0`.
- Vendor the contracts `v0.11.0` generation-manifest schema, which records the
  five delegated host paths (`surface.panel.radius`,
  `surface.panel.border-width`, `surface.card.radius`,
  `surface.control.radius`, `surface.cell.radius`) and keeps
  `surface.pill.radius` explicit. Add the host-rectangle positive fixture and
  the pill-radius negative fixture; keep the existing host fixture.
- The assets `v0.18.0` skin envelope is unchanged structurally: five manifests,
  eleven templates (ten CSS targets plus the rofi `rasi` artifact), ten CSS
  targets and one artifact. `scripts/pin-audit.py` audits the same fail-closed
  sets and now names `v0.18.0`. No apply, runtime/assets/composition/app edits
  or live state writes.

## 0.1.60

Phase 3A-4 format-aware skin consumers. Behavior/schema change release; full
`make gates` + `make ci-gates-parity` (not only `gates-pin`).

- Mirror `dotfiles-assets v0.17.0` and contracts `v0.10.0` in every engine pin,
  composition fixture and test. Vendor the contracts `v0.10.0`
  generation-manifest schema (optional `appearance.artifacts`; format is
  `rasi|conf|theme`, CSS stays exclusively in `targets`) and move
  `verify_generation_contract_tag` / `verify_skins_expected_contract_tag` plus
  the schema envelopes to `v0.10.0`.
- `state_links` adds provisioning-owned appearance links for GTK3, GTK4 and
  rofi: `config/gtk-3.0/appearance.css -> current/appearance/gtk3.css`,
  `config/gtk-4.0/appearance.css -> current/appearance/gtk4.css`, and
  `config/rofi/appearance.rasi -> current/appearance/rofi.rasi`. The same
  create-then-assert flow owns them; no generation-specific or app-tag route.
- GTK3/GTK4 `gtk.css` import `appearance.css` after `colors.css`; the rofi
  launcher imports `../appearance.rasi` after its one `../colors.rasi` import.
  App-owned rules, selectors and structure stay intact; re-runs do not
  duplicate imports.
- `verify` accepts the assets v0.17.0 skin envelope (five manifests, ten CSS
  targets plus the rofi `rasi` artifact), asserts the committed generation
  CSS targets and non-CSS artifacts, resolves the new stable links, and
  rejects `.css`-named artifacts. Pin audit now covers the ten CSS targets and
  the rofi artifact. No apply, runtime/assets/composition/contract edits or
  live state writes.

## 0.1.59

Phase 0 hardening for the skin consumer plane. Behavior change release; full
`make gates` + `make ci-gates-parity` (not only `gates-pin`).

- `scripts/pin-audit.py` now fails when `verify_skins_manifest_names` is not
  exactly the released five manifests (`glass`, `flat`, `paper`, `terminal`,
  `terminal-host`) or when `verify_skins_template_files` is not exactly the
  released eight consumer targets (seven AGS targets plus `wlogout`). It stays
  a structural pin audit, not a schema validator. Regression tests prove a
  missing `terminal-host`, an extra manifest, a missing wlogout target, and an
  extra target all fail.
- `wlogout_config` writes an empty provisioning-owned
  `<install>/config/wlogout/appearance.css` fallback only when no appearance
  file/link exists. The static `style.css` can therefore import
  `appearance.css` last during early bootstrap without a GTK import error. An
  existing stable symlink is preserved (stat + create-if-absent,
  `copy force: false`); the post-seed `state_links` role replaces a regular
  fallback with the real `current/appearance/wlogout.css` link, so no stale
  fallback survives a seed. No runtime artifact enters an app tag and there is
  no live-reload lane.
- Refresh the terminal-host test fixture (`terminal-host.toml` + the fifth
  manifest in the deployed-skin helper) and the stale wlogout static-template
  assertions left from the v0.16.0 pin release. No composition/runtime/app/
  contract files change and no apply runs.

## 0.1.58

Pin-only release: mirror `dotfiles-assets v0.16.0` (`terminal-host` skin) and
include the fifth manifest in verify expectations. Uses `gates-pin`; no
behavior or contract change.

## 0.1.57

Pin-only release: mirror `dotfiles-assets v0.15.3` (wlogout focused/hovered
cards retain the card background; ring/ink only). Uses the local
`pin-audit`/`gates-pin` lane; no behavior or contract change.

## 0.1.56

Pin-only release: mirror `dotfiles-assets v0.15.2` (wlogout card mapping and
panel-aligned geometry) and add the local `pin-audit` / `gates-pin` lane for
version/fixture-only changes. No runtime behavior or contracts change.

## 0.1.53

Mirror `dotfiles-assets v0.15.1` (wlogout static stylesheet now owns only
structure/motion; generated skin owns paint/rhythm) and adopt the 3-variable
wlogout render context. Contracts `v0.9.0` and runtime-independent behavior are
unchanged.

# Changelog

## 0.1.98

Mirror `dotfiles-assets v0.22.4` (clipboard overlay paint-only skin on
`surface.panel`). Every active assets pin, fixture, pin-audit entry and
hardcoded assertion moves to `v0.22.4`; release metadata is `0.1.98`. No
engine behavior change.

## 0.1.52

Accept the released contracts v0.9.0 skins envelope shipped by assets v0.15.0
(BUG-012, live SKIN-HOST-DEFAULTS cutover).

- `verify_skins_expected_contract_tag` moves from **v0.7.0** to **v0.9.0**,
  matching the assets v0.15.0 `skins/schema.json` and `skins/contracts/PIN`.
  The live `apply`/`verify` no longer rejects a correctly deployed v0.15.0
  corpus at the skins envelope assertion.
- The deployed-envelope assertion keeps the schema_major, canonical tag,
  manifest/json/artifact delegate, five token-group and resolved `tokens.json`
  checks and now explicitly requires the fourth canonical vendored schema,
  `generation-manifest.schema.json`, in `canonical.vendored_paths`.
- `verify_skins_contract_files` includes `generation-manifest.schema.json`, so
  the PIN sha256 assertion covers all seven v0.9.0 vendored contracts.
- Regression tests prove the v0.15.0/v0.9.0 fixture passes, stale v0.7.0 and
  v0.14.0 canonical tags fail, a missing canonical tag or generation path
  fails, and the host-bearing contracts v0.9.0 generation fixture stays valid.
  Contracts v0.9.0 / assets v0.15.0 mirrors and all v3 behavior are unchanged.

## 0.1.51

Mirror contracts v0.9.0 and assets v0.15.0 for the host-defaults cutover
(REQ-034, SKIN-HOST-DEFAULTS).

- Every engine `*_assets_pinned_tag` mirror, the composition fixture
  `assets.yaml` (tag + four checkout sources) and `program-tuple.yaml` move to
  **dotfiles-assets v0.15.0**. The v3 app tags, runtime-independent behavior,
  `state_links` and the wlogout appearance link are unchanged.
- `verify_generation_contract_tag` and the vendored contract fixtures move to
  **contracts v0.9.0**. `tests/fixtures/contracts/v0.9.0/` carries the frozen
  generation-manifest and appearance-refresh-result schemas plus the PIN/hashes.
- Verify keeps `generation_manifest_version: 3`. It now accepts the optional
  contracts v0.9.0 `host` block (`source: hyprland`, mapping `version: 1`,
  `fingerprint`, non-empty `defaults`) with a matching `intent.host`; a host
  block without `intent.host` or with a mismatched fingerprint fails closed.
  All hash, generationHash/current and locality checks are unchanged.
- The composition fixture tuple pins `contracts: v0.9.0`,
  `dotfiles-assets: v0.15.0`, `ags-platform: v1.0.1`; a `SKIN-HOST-DEFAULTS`
  cutover that pins `dotfiles-runtime: v1.1.0` can consume installer v0.1.51.

## 0.1.50

Provision the wlogout appearance consumer link (REQ-033, SKIN-WLOGOUT slice).

- `state_links` adds the provisioning-owned stable link
  `<install>/config/wlogout/appearance.css ->
  $XDG_STATE_HOME/dotfiles/current/appearance/wlogout.css` beside the four
  palette links. It names the one `current` commit pointer; no generation path
  and no `<install>/apps/<tag>` route. The link is created even on a fresh
  state root and asserted to resolve once a generation is committed.
- `verify` re-asserts the raw link target as
  `current/appearance/wlogout.css`, follows it to a regular file, and rejects a
  generation directory or app-tag route. It also proves the rendered static
  wlogout sheet imports the generated `appearance.css` **last** while the
  palette import stays first (W-2.5/W-2.6).
- `wlogout_config` renders the assets v0.14.0 template unchanged: the new
  generated import is relative and needs no render variable. Wallpaper, icons,
  layout IDs and transitions remain app-owned; there is no live-reload lane
  (wlogout re-reads CSS on the next launch, W-2.8).
- Every engine `*_assets_pinned_tag` mirror, the composition fixture
  `assets.yaml` (tag + four checkout sources) and `program-tuple.yaml` move to
  **dotfiles-assets v0.14.0**. `contracts: v0.8.0` and
  `ags-platform: v1.0.1` stay unchanged. `dotfiles-v3` is not edited here; its
  cutover must pin `dotfiles-assets: v0.14.0` and
  `dotfiles-provision: v0.1.50` after this release.

## 0.1.49

Mirror the seven v3 AGS app patch releases in the engine fixtures (REQ-032).

- The final all-standalone app-list fixture and the composition fixture
  `apps.yaml` pin the patch releases built on `ags-platform` v1.0.1: bar
  **v0.6.1**, notifications **v0.5.1**, capture **v0.7.1**, clipboard
  **v0.6.1**, and wallpaper-selector/icme/btop-theme-studio **v0.5.1**. The
  app releases carry no behaviour changes; fixture repos remain placeholders.
- `test_ags_apps_units_role.py` follows the same inventory, including the
  hardcoded bar cutover units, so the host simulation installs and bumps the
  patch tags. Lane and supervision fields (`launch`, `autostart`, ownership,
  links) are unchanged.
- `ags-platform: v1.0.1`, `contracts: v0.8.0`, `dotfiles-assets: v0.13.0`,
  the Generations v3 `version: 3` verify contract and the v3 locality
  behaviour are untouched. `dotfiles-v3` is not edited here.

## 0.1.48

Mirror the `ags-platform` v1.0.1 patch in the engine pins (REQ-031).

- The `ags_platform` role installs **v1.0.1**; the `verify` mirror follows.
  The unit dir, pin file and shared app-install shortcut still derive from the
  one `ags_platform_version` var.
- The composition fixture `program-tuple.yaml` moves to
  `ags-platform: v1.0.1` while keeping `contracts: v0.8.0` and
  `dotfiles-assets: v0.13.0`. The current v3 app tags are unchanged (bar
  v0.6.0, notifications v0.5.0, capture v0.7.0, clipboard v0.6.0,
  wallpaper-selector/icme/btop-theme-studio v0.5.0).
- The host-stand-in fixtures and assertions in `test_ags_platform_role.py`,
  `test_ags_apps_units_role.py` and `test_verify_role.py` move to v1.0.1.
  v1.0.1 fixes the appearance CSS hex-literal validation so an ID selector is
  no longer false-positived as a literal hex colour. Generations v3 locality
  and the `version: 3` verify contract are unchanged.

## 0.1.47

Fix verify's stable consumer-link assert so it renders and fails cleanly
(BUG-011).

- The assert loop zips two registered `stat` result lists, so each `pair.N`
  is a task-result dict. `fail_msg` and the raw-target condition now read
  `pair.1.item.path` / `pair.1.item.target` instead of the non-existent
  `pair.N.path` / `pair.N.target`. Ansible finalizes `fail_msg` before the
  conditions run, so the old form failed argument finalization on every host
  reaching the task and broke verify/apply even when every link was correct.
- Regression tests run the real `verify.yaml` from the consumer-link block:
  the passing topology renders the assert cleanly, while a wrong or missing
  link fails with the link path and the normal assertion message (never
  `object of type 'dict'`).
- Also corrected the v3 generation-target condition's over-escaped
  backreference (`appearance/\1.css` in a conditional parsed as a control
  character) to `appearance/\\1.css`, and updated the full-verify negative
  lock to delete the palette file verify actually reads
  (`current/palette/colors.conf`). Both were latent test/verify failures
  masked by the consumer-link finalization error.

## 0.1.46

Finish the v3 cutover engine edges: accept an idempotent seed and sweep
historical app tags (BUG-010).

- `runtime-seed` accepts rc=0 with an existing `current/manifest.json` even
  when the generation did not advance. A second apply that derives the same
  generation is a successful idempotent commit; the existing v3 assertion still
  proves the manifest parses and `generationHash` equals the current target
  basename. A tolerated rc=1 still requires fresh/changed valid state, and
  rc>1 fails.
- `ags_apps_units` adds a migration sweep for every installed app tag under
  `<install>/apps/<installDir>/<tag>/`, not just the tag the run pins. It
  removes only the documented runtime-artifact allowlist (`appearance.css`,
  `skin.css`, `skin.json`, `tokens.json`, `colors*`) as files/symlinks; app
  source, `.git`, real directories and non-tag paths are untouched. The
  per-app current-tag sweep and immutability assert remain.
- Regression tests cover the idempotent seed, rc=1 fresh/no-manifest and rc>1,
  historical-tag artifact removal with byte-identical source, and the
  verify-shaped recursive find matching nothing after the sweep.

## 0.1.45

Make the v3 cutover stop and explicitly start always-on AGS units (BUG-009).

- `ags_apps_units` quiesce now stops an existing `launch: always` systemd
  `--user` unit first (`systemctl --user stop`, which runs `ExecStop=ags quit`)
  under the shared launch lock, then bounded-waits for the unit to leave
  `active` and the D-Bus name to release before any link is repointed.
- After the spine/XDG/bin/launcher surfaces point at the new tag, the role
  reloads the user manager, enables the unit, refuses an already-active unit,
  and runs an explicit `systemctl --user start`. It then asserts the unit is
  `active` with a main PID, so an old always-on process can no longer survive
  a tag bump. The bar (`dotfiles-ags-bar.service`) and notifications
  (`dotfiles-ags-notifications.service`) follow the same path.
- Manager-less hosts keep the `default.target.wants` enablement path; no
  `systemctl` stop/start is attempted without a live user manager.
- Regression tests cover the active-unit stop → relink → start order (old and
  new link targets), the inactive/manager-less path, a failed start, the
  bounded stop timeout, no raw always-on launch, and unchanged on-demand
  behaviour.

## 0.1.44

Mirror the final Generations v3 composition: `ags-platform` v1.0.0 and the v3
app releases (REQ-030).

- The `ags_platform` role installs **v1.0.0**; the `verify` mirror follows.
  The unit dir, pin file and shared app-install shortcut still derive from the
  one `ags_platform_version` var.
- The final all-standalone app-list fixture and the composition fixture
  `apps.yaml` pin the v3 released generation: bar **v0.6.0**, notifications
  **v0.5.0**, capture **v0.7.0**, clipboard **v0.6.0**, and
  wallpaper-selector/icme/btop-theme-studio **v0.5.0**. Fixture repos remain
  placeholders and the inventory test names the same map.
- The composition fixture `program-tuple.yaml` moves to
  `ags-platform: v1.0.0`; `contracts: v0.8.0` and `dotfiles-assets: v0.13.0`
  stay unchanged. The Generations v3 locality work from 0.1.43 (generation
  manifest `version: 3`, stable consumer links, immutable app tags) is
  untouched.
- Host stand-ins in the platform, AGS-app and verify tests follow both pins.
  `dotfiles-v3` is not edited here.

## 0.1.43

Deploy Generations v3 artifact locality in the engine (REQ-029).

- New `state_links` role (post-seed play) owns the stable links for the
  non-runtime palette consumers: `config/gtk-3.0/colors.css`,
  `config/gtk-4.0/colors.css`, `config/rofi/colors.rasi` and
  `config/btop/themes/colors.btop.theme` point at
  `$XDG_STATE_HOME/dotfiles/current/palette/...`. The runtime never repoints
  them and no AGS app tag is in the read path.
- `wlogout` imports the palette directly from
  `current/palette/colors.gtk.css`; the old `config/ags/colors.css` runtime
  pointer is gone.
- `runtime-seed` asserts one committed v3 generation
  (`current/manifest.json`, `version: 3`, `generationHash` == current target
  basename) instead of v2 consumer links under the install spine.
- `ags_apps_units` sweeps pre-v3 runtime artifacts (`appearance.css`,
  `skin.css`, `skin.json`, `tokens.json`, `colors*`) from an existing tag on
  reinstall/rollback and verifies the tag carries none; live apps are checked
  against the generation-bound `appearance-refresh` protocol.
- `verify` reads `current/manifest.json` and the manifest's
  `current/appearance/<configDir>.css` targets when a generation exists
  (absent-tolerant before the first seed), asserts the stable consumer links
  resolve through `current/palette/`, and fails when a runtime artifact or a
  state symlink targets an immutable app tag.
- The composition fixture tuple moves to `contracts: v0.8.0`; the engine
  vendors the frozen generation-manifest and appearance-refresh-result schemas
  with a PIN and tests. `dotfiles-v3` and the assets/app/runtime pins are not
  edited here.

## 0.1.42

Mirror `ags-platform` v0.9.1 in the engine pins (REQ-028).

- The `ags_platform` role installs **v0.9.1** (palette mode metadata, required
  by theme-producer v0.6.0 output); the `verify` mirror follows. The unit dir,
  pin file and shared app-install shortcut still derive from the one
  `ags_platform_version` var, so no path literal changes.
- The composition fixture `program-tuple.yaml` moves to
  `ags-platform: v0.9.1` while `contracts: v0.7.0` and
  `dotfiles-assets: v0.13.0` stay unchanged. Platform unit tests and host
  stand-ins follow.
- `dotfiles-v3` `make deploy-coverage` now resolves the tuple's platform tag
  against this engine; a temporary copy with `installer.pin: v0.1.42` passes.

## 0.1.41

Pin the final seven-app AGS release tags in the engine fixtures (REQ-027).

- The final all-standalone app-list fixture and the composition fixture
  `apps.yaml` now pin the released generation: bar **v0.5.0**, notifications
  **v0.4.0**, capture **v0.6.1**, clipboard **v0.5.0**, and
  wallpaper-selector/icme/btop-theme-studio **v0.4.1**. Fixture repos remain
  placeholders.
- The `ags_apps_units` execution tests create each fake app repo at the
  fixture tag and assert install paths, `pinned` records, rollback re-tags and
  tag bumps from `entry["tag"]`; no stale `v0.1.0` topology assumption
  remains. A test asserts the seven-app inventory equals the final tag map.
- The verify provisioned-layout simulation already builds each AGS unit from
  `entry["tag"]`, so it now installs and verifies the same final inventory.
  `dotfiles-v3` is not edited here.

## 0.1.40

Consume dotfiles-assets v0.13.0: the fourth built-in skin and layout cleanup
(REQ-026).

- Every `*_assets_pinned_tag` mirror (all nine roles), the composition
  fixture `assets.yaml` (tag + four checkout sources) and
  `program-tuple.yaml` move to **dotfiles-assets v0.13.0**. The contracts PIN
  stays **v0.7.0**.
- The deployed skin-plane verify accepts the fourth Appearance v2 built-in
  `terminal` (dense monospace, square/hairline) alongside `glass`, `flat` and
  `paper`, and expands all seven `<configDir>.gtk.css.j2` templates through
  every manifest × mode.
- Terminal is checked structurally: `surface.panel.radius = 0` and a
  `monospace` `type.font-family`. The retired CSS-min
  `layout.ags-capture`/`layout.ags-btop-studio` blocks must be absent, while
  other optional layout groups remain optional. The v2 nested-group,
  appearance-json and contracts PIN sha256 checks are unchanged.
- Runtime-owned `config/<configDir>/skin.css`/`skin.json` pointers remain
  optional when absent and still must resolve into `current/` when present.

## 0.1.39

Verify always-on AGS apps by unit ownership, not autostart (REQ-025).

- `ags_apps_units` splits the assets-owned autostart assertion by launch
  policy (AD-32, assets v0.12.1): `launch: always` apps (bar, notifications)
  must have **zero** `--expect-instance` lines in
  `configs/hypr/autostart.lua` and are verified through their installed,
  enabled `dotfiles-ags-*.service` systemd `--user` unit; `launch: on-demand`
  entries that declare an autostart identity (capture, clipboard) keep exactly
  one `ags-run-locked` launch line.
- The always-on unit surface (unit file plus its `default.target.wants` link)
  is checked after render/enable by `_verify_always_on_unit.yml`. The `verify`
  mirror applies the same launch-policy split.
- Test fixtures use the actual assets v0.12.1 autostart shape (no `ags` /
  `notifications` launches), with positive and negative execution tests for
  both branches.

## 0.1.38

Mirror the `dotfiles-v3` Appearance v2 program tuple (REQ-024).

- The `ags_platform` role and its `verify` mirror install/verify
  **v0.9.0**; the unit dir, pin file and shared shortcut still derive from
  the one `ags_platform_version` var.
- Every `*_assets_pinned_tag` mirror (all nine roles), the composition
  fixture `assets.yaml` (tag + checkout sources) and `program-tuple.yaml`
  move to **dotfiles-assets v0.12.2**. The tuple's `contracts` pin is
  **v0.7.0**. `dotfiles-v3` is not edited here.
- The assets and verify `skins` schema support window is **2**, so the
  v0.12.2 Appearance v2 `skins/schema.json` is accepted before the first
  copy and re-checked in the deployed tree.
- The deployed skin-plane verify now reads v2 data: `schemaVersion = 2`
  manifests with nested
  `groups.surface/state/type/ink/layout` (plus `mode.dark`/`mode.light`
  overrides), all seven `<configDir>.gtk.css.j2` templates with v2
  placeholder paths, the resolved `tokens.json` contract
  (`{version: 2, surface, state, type, ink, layout}`), and the vendored
  contracts PIN **v0.7.0** with a sha256 check for every appearance/skin
  schema. The v1 `schema_major`/24-token/`hairline-w` checks are gone.
- Runtime-owned `config/<configDir>/skin.css`/`skin.json` pointers remain
  optional when absent and still must resolve into `current/` when present.

## 0.1.37

Supervise the two always-on AGS apps with systemd `--user` units (REQ-023).

- `ags_apps_units` now renders `dotfiles-ags-bar.service` and
  `dotfiles-ags-notifications.service` from the one composition app list into
  `~/.config/systemd/user/`. `launch: always` selects the units; the unit's
  `configDir`/`instance` come straight from the manifest. On-demand apps keep
  their launchers and are never unit-ized.
- Units use `Type=simple`, `ExecStart` via the shared launch lock,
  `ExecStop=/usr/bin/ags quit -i <instance>`, `Restart=on-failure`,
  `RestartSec=2`, `TimeoutStopSec=10`, `KillMode=mixed`,
  `After=graphical-session.target` and `WantedBy=default.target`.
- The installer enables and starts each unit when a live `systemctl --user`
  manager exists; without one it creates the `default.target.wants/` symlink
  (R-6) and verify/doctor is the loud check. The previous raw always-on start
  is gone, and rollback restarts an always-on previous instance through its
  unit.
- `ags-run-locked` gains `--exec`: acquire the shared lock, refuse an
  already-running expected instance (non-zero, so a delegated `ags run` exit 0
  becomes a unit failure), close the flock fd (`9>&-`) and exec the real
  command in the foreground. The existing background/register-and-exit mode is
  unchanged.
- `verify` asserts the static unit contract: both files exist, the enabled
  wants link exists, `ExecStop` uses `ags quit -i`, and the unit's config path
  and instance match the app list. Live unit/PID/bus-owner/orphan checks are
  handed to the runtime doctor (RFC §4.3).

## 0.1.36

Mirror `ags-platform` v0.8.0 in the engine pins (REQ-022).

- The `ags_platform` role installs `v0.8.0`; the `verify` mirror follows. The
  unit dir, pin file and the shared app-install shortcut still derive from the
  one `ags_platform_version` var, so no path literal changes.
- The composition fixture `program-tuple.yaml` moves to
  `ags-platform: v0.8.0`, `contracts: v0.6.0` and keeps
  `dotfiles-assets: v0.11.0`. Platform unit tests and host stand-ins follow.
- v0.8.0 ships the app-scoped `createAppSkin` generation the final standalone
  apps import. The assets pin and the skins verify plane are unchanged.
- `dotfiles-v3` `make deploy-coverage` now resolves the tuple's platform tag
  against this engine; a temporary copy with `installer.pin: v0.1.36` passes.

## 0.1.35

Consume `dotfiles-assets` v0.11.0 (per-app skin templates).

- Every `*_assets_pinned_tag` mirror and the composition fixture
  (`assets.yaml` tag + checkout sources, `program-tuple.yaml`) move to
  **v0.11.0**.
- v0.11.0 adds six per-app GTK templates beside the bar template:
  `ags-clipboard`, `ags-notifications`, `ags-wallpaper-selector`,
  `ags-capture`, `ags-icme` and `ags-btop-studio`. The `skins` class now ships
  seven `<configDir>.gtk.css.j2` files; the manifests, contracts/PIN and local
  `schema.json` bytes are otherwise unchanged (contracts stay at v0.6.0).
- `assets` keeps mirroring the `skins/` class to `<install>/skins` as data
  only. The class map and manifest reader still accept the sixth `skins`
  class with the new tag.
- `verify` now checks all seven deployed templates, not just `ags`: every file
  is non-empty, carries `{{SKIN_` placeholders, and every placeholder maps to
  one of the 24 frozen v1 tokens. Each manifest must carry all 24 tokens
  (including `hairline-w`), so every placeholder resolves on glass/flat/paper.
  The manifest presence check now tolerates a missing path cleanly instead of
  erroring on a missing `stat` attribute. The vendored contracts still re-hash
  against `contracts/PIN` v0.6.0.
- Runtime-owned `config/<configDir>/skin.{css,json}` checks remain
  optional-when-present, so a fresh install is green before the first
  reconcile.

## 0.1.34

Deploy the assets skin plane into the spine (REQ-020).

- `dotfiles-assets` moves to **v0.10.0**: every `*_assets_pinned_tag` mirror,
  the fixture manifests/tuple and the pin tests follow. v0.10.0 adds the
  `skins` class (three v1 manifests, the `ags.gtk.css.j2` template, the
  contracts v0.6.0 vendored schemas + PIN and the local schema envelope); the
  existing icons/templates/configs/content/desktop bytes are unchanged.
- `assets` mirrors the `skins` class to `<install>/skins` as data. This is the
  runtime's FIRST skin root (`dotfiles-runtime derive._skin_roots`), ahead of
  `config/skins` and the pinned `<install>/assets/<tag>/skins` checkout. No
  template is rendered and no skin is reconciled by provisioning.
- `assets`/`verify` treat `skins/schema.json` as a schema-bearing class window
  (`schema_major: 1`), read before the first copy and re-read from the deployed
  checkout.
- `verify` checks the deployed skin plane: the three manifests keep the pinned
  v1 shape (`schema_major`, `name`, `hairline-w`, six groups), the template
  carries `{{SKIN_` placeholders, and the vendored contracts re-hash against
  `contracts/PIN` (v0.6.0, three sha256 values).
- `verify` checks the runtime-owned AGS skin pointers
  (`config/<configDir>/skin.css`, `skin.json`) ONLY when present: a fresh
  install has none before the first reconcile/seed, while a dangling or
  non-`current/` pointer fails. Provisioning still owns only the AGS config
  dir + XDG spine link (`ags_apps_units`); `config_links`/`config_copies` do
  not claim an AGS basename.
- Domain: `AssetKind.SKINS` maps to the `skins` spine segment; the assets
  manifest reader accepts the sixth `skins` class.

## 0.1.33

Consume `ags-platform` `v0.5.0` (capture-cluster request contract).

- The `ags_platform` role installs `v0.5.0`; the `verify` mirror follows.
- The composition fixture `program-tuple.yaml` and the platform unit tests move
  to `v0.5.0`. `contracts` stays `v0.3.0`; `dotfiles-assets` is unchanged.
- v0.5.0 adds `ports/capture-cluster.ts` (validation, migration/response shape)
  used by `ags-bar v0.3.0` and `ags-capture-tool v0.3.x`. No other role behavior
  changes.

## 0.1.32

Consume dotfiles-assets v0.6.4 (rofi + wlogout static configs on roles).

- Every `*_assets_pinned_tag` mirror, fixture manifest and test expectation
  moves to `v0.6.4`.
- v0.6.4 fixes rofi's invariant error-red window by migrating its config to
  `palette.v1` roles; wlogout's template follows the same roles.
- The wlogout wiring gate and its unit tests now assert the semantic roles
  (`@on_surface`, `@primary_container`) instead of the retired `@color_1x`
  carrier tokens. The `v0.6.2` autostart fixture is unchanged.

## [0.1.31] - 2026-11-01

### Changed

- **ags-platform pin moves `v0.3.0` → `v0.4.0` (REQ-017):** the `ags_platform`
  role and its `verify` mirror install `v0.4.0`, and the composition
  `program-tuple.yaml` fixture follows. v0.4.0 ships theme-provider Phase A (the
  typed `palette()` role API and one subscription); legacy `@color_*` CSS
  behavior is byte-identical, so no app-code or role changes are required.
  `contracts` stays `v0.3.0` and `dotfiles-assets` stays `v0.6.3`.

## [0.1.30] - 2026-10-31

### Changed

- **CSG retired from provisioning (REQ-016):** `tpr` is the sole palette
  producer (runtime >= v0.5.1 rejects `csg`). Removed the csg settings
  template and `settings_csg_image_tag`, the `csg-templates` asset source /
  copy / native-checkout assertion, the csg config dirs and config-links
  symlink, the csg verify legs (checkout, pin, contract and four images), the
  csg image build from `cli_tools`, and the csg entries from the composition
  fixtures. `runtime_palette_producer` now defaults to `tpr` and the
  `runtime_daemon` domain assert accepts only `tpr`.
- Domain enums drop `Capability.CSG` and `AssetKind.CSG_TEMPLATE`; manifests
  without csg remain fully supported, since producer choices stay owned by
  the composition manifests.

## 0.1.29

Consume dotfiles-assets v0.6.3 (semantic-role icon mappings, REQ-008 Phase B).

- Every corpus pin mirror moves to `v0.6.3`: `assets`, `verify`,
  `btop_config`, `compositor_configs`, `config_copies`, `display_manager`,
  `kitty_config`, `wlogout_config`, `zsh_config`; plus the composition
  fixtures (assets, program-tuple) and test expectations.
- `v0.6.3` replaces all `colorN` icon pins with semantic tpr roles, adds
  `on_backdrop` for wallpaper-floating glyphs, declares `surface:` classes and
  empties the legacy baseline (`legacy_baseline=0`).
- The `v0.6.2` autostart fixture filename is kept; its content is unchanged in
  v0.6.3.

Notable changes to the `dotfiles-provision` repo. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow the git tags
(`vMAJOR.MINOR.PATCH`, annotated, never moved).

## [Unreleased]

## [0.1.28] - 2026-10-30

### Changed

- **`cli_tools` consumes the composition manifest as its single pin source
  (REQ-014):** the role now loads
  `{{ cli_tools_manifests_dir }}/cli-tools.yaml` at run time (the file passed
  through `--manifests-dir`) and takes `cli_tools` from its `entries` list. The
  hardcoded engine pin list is deleted, so bumping a tag in the composition —
  e.g. tpr/runtime to `v0.5.0` — now changes what bootstrap clones, installs,
  records in `pinned` and image-tags. No pin values moved in this commit.
- **Manifest validation fails loud before any clone/install:** `kind:
  cli-tools` and a non-empty `entries` list are required; every entry needs a
  unique safe `name` (`^[a-z][a-z0-9-]*$`), exactly one addressing shape
  (`source` XOR `repo` + `tag`), and non-empty values. Errors name the offending
  entry and field (duplicate name, both shapes, missing/empty repo or tag,
  unsafe name, missing kind, empty entries).
- **Resolved pins are published as facts:** `cli_tools_tags` maps each pinned
  name to its tag, so later plays/roles can derive tag-qualified paths from the
  pin (e.g. an `assets.yaml` template `source`) instead of hardcoding it.
- **Tests prove run-time resolution:** the old role-vs-manifest parity test is
  replaced by real `ansible-playbook` runs of the role's var-load + validation
  tasks against fixture manifests; arbitrary distinct tags resolve into
  `cli_tools_tags`, and malformed manifests fail with the named error. Verify,
  assets and settings pin mirrors are now checked against the manifest the role
  actually reads.
- **Verify/assets/settings pin mirrors deleted (REQ-014):** the CLI pins those
  roles still carried as literals (`verify_*_version`,
  `settings_*_image_tag`, `assets_{csg,tpr}_pinned_tag`) now derive from
  `cli_tools_tags.<name>`, the fact `cli_tools` publishes from the composition
  manifest. A composition pin bump therefore moves the tag-qualified checkout,
  templates source, rendered image tag and verify handshake in one edit. The
  contract-version vars derive as the tag without its leading `v` where the
  executable handshake compares that value (csg's contract generation stays
  `0.2.0` — it is a separate axis from csg's package tag). The tests render each
  derivation with a sample `cli_tools_tags` to prove the resolved paths and
  versions come from the manifest; the assets corpus pin (`assets_pinned_tag`,
  `v0.6.2`) is untouched.

### Notes

- No engine-side pin bump; the composition fixture keeps csg `v0.2.2`, weg/itr
  `v0.2.0`, tpr `v0.4.0`, runtime `v0.4.1`.
- The orchestrator tags/releases after review; this commit does not tag, merge
  or push.

## [0.1.27] - 2026-10-29

### Changed

- **Runtime-owned palette producer config (BUG-007/BUG-008):** the
  `runtime_daemon` role now renders
  `<install>/config/dotfiles-runtime/producer.json` from
  `runtime_palette_producer` (`csg`|`tpr`) and `runtime_palette_tpr_engine`
  (default `native`), with `tpr_runtime: container`. The daemon, CLI and
  `runtime-seed` all resolve this ONE file at operation time; the old
  `environment.d` switch and the unit's `Environment=` producer line are
  removed, so ambient `RUNTIME__PALETTE__*` env is no longer authoritative and
  the seed can no longer silently fall back to csg. `config/dotfiles-runtime`
  joins the filesystem spine and verify asserts the config matches the
  selected values.
- **tpr runs in container mode (BUG-007):** provisioning no longer expects a
  host `tpr-native` helper (the manual `~/.local/bin` copy is not a supported
  path). When `producer=tpr`, verify asserts the selected engine image exists
  and runs a bounded real `tpr generate` into a temp directory, failing if the
  selected producer cannot generate.
- **rofi/gtk/btop palette links are post-seed (BUG-006):** `config_links` is
  split into pre-seed settings links and post-seed palette-consumer links
  (`gtk-3.0`, `gtk-4.0`, `rofi`, `btop`). Bootstrap order becomes
  `config-links → runtime-seed → config-links-post-seed → display-manager →
  verify`, so rofi never exposes a `colors.rasi` import before the seed
  creates it. `runtime-seed` now captures pre-state and requires a fresh
  `current.json` plus every consumer link to resolve; rc 1 is accepted only
  when those postconditions hold, otherwise bootstrap fails with the missing
  path. `verify` asserts the rofi/gtk/btop/AGS consumer links are symlinks
  into `dotfiles/current` and that their targets resolve.
- **`dotfiles-runtime` pin moves `v0.4.0` → `v0.4.1`:** the `cli_tools` role,
  the composition fixture (`cli-tools.yaml`) and the `verify` mirror
  (`verify_runtime_version` / `verify_runtime_tool_version = 0.4.1`). Runtime
  v0.4.1 implements the producer config reader and the tpr container runtime.
- **`csg` pin moves `v0.2.1` → `v0.2.2`:** every csg mirror moves together —
  `cli_tools`, the fixture manifest, `assets_csg_pinned_tag` and the fixture
  `csg-templates` source, `settings_csg_image_tag`, and `verify_csg_version`.
  The invocation contract token stays `0.2.0`.
- **No other pin moves:** `weg v0.2.0`, `itr v0.2.0`, `tpr v0.4.0`,
  `dotfiles-assets v0.6.2` and ags-apps/ags-platform are unchanged.

### Notes

- The runtime/CSG tags are released by the orchestrator after their own gates;
  this engine commit does not tag, merge or push.
- No host provision and no `dotfiles-v3`, assets or app-repo edits.

## [0.1.26] - 2026-10-29

### Changed

- **`dotfiles-runtime` pin moves `v0.3.0` → `v0.4.0`:** the `cli_tools` role and
  the composition fixture (`cli-tools.yaml`) install the new runtime tag, and
  the `verify` mirror moves `verify_runtime_version: v0.4.0` /
  `verify_runtime_tool_version: 0.4.0`. Runtime v0.4.0 adds the palette producer
  seam (`TprAdapter`, the `THEME__` allowlist, the producer fingerprint in the
  cache key and `RUNTIME__PALETTE__PRODUCER` defaulting to `csg`). The engine
  only consumes the tag; no producer is activated here.
- **No other pin moves:** `csg v0.2.1`, `weg v0.2.0`, `itr v0.2.0`,
  `tpr v0.4.0`, `dotfiles-assets v0.6.2`, ags-apps/ags-platform and the tpr
  engine choice (`csg` remains the shipped default producer) are unchanged.

### Notes

- No host provision, no tag/push, and no `dotfiles-v3`, assets or app-repo
  edits. Consumers pick up the new pin by moving their engine pin to `v0.1.26`.

## [0.1.25] - 2026-10-28

### Changed

- **`tpr` pin moves `v0.1.0` → `v0.4.0`:** every theme-producer mirror moves in
  one commit — the `cli_tools` role and the composition fixture
  (`cli-tools.yaml`), `settings_tpr_image_tag` (the rendered
  `tpr-settings.toml` `[container] image_tag`), `assets_tpr_pinned_tag` (and
  the derived `tpr-templates` source in `assets.yaml`), and `verify_tpr_version`
  with its three engine-qualified image references (`tpr-base-*`,
  `tpr-matugen-*`, `tpr-native-*`). Theme-producer v0.4.0 brings the
  configurable scheme policy (`scheme-smart`, profiles `balanced`/`vivid`/
  `muted`/`source-faithful`), smart projection mode (source-luminance
  light/dark selection) and the legacy token compatibility aliases
  (`color_background`/`color_foreground`/`color_cursor`, zero-padded
  `color00..15`).
- **No other pin moves:** `csg v0.2.1`, `weg v0.2.0`, `itr v0.2.0`,
  `dotfiles-runtime v0.3.0`, `dotfiles-assets v0.6.2`, ags-apps/ags-platform and
  the tpr engine choice (`csg` remains the shipped default producer) are
  unchanged.

### Notes

- No host provision, no tag/push, and no `dotfiles-v3`, assets or app-repo
  edits. Consumers pick up the new pin by moving their engine pin to
  `v0.1.25`.

## [0.1.24] - 2026-10-28

### Fixed

- **Bootstrap order:** `compositor-configs.yaml` now runs before
  `ags-apps-units.yaml`, so the app role reconciles each app's autostart entry
  against the current assets-owned `hypr/autostart.lua` instead of the previous
  pin's copy. `gui-tools` still precedes the installer (dunst must be masked).
- **tpr checkout path:** `assets` and `verify` now read the tpr checkout at
  `<install>/cli-tools/tpr/<tag>`, the path `cli_tools` actually installs
  (`<install>/cli-tools/<name>/<tag>`). The deployed config dir stays
  `config/theme-producer`; tpr remains installed as the opt-in producer.

## [0.1.23] - 2026-10-28

### Changed

- **`dotfiles-runtime` pin moves `v0.2.3` → `v0.3.0`:** the `cli_tools` role
  installs the new runtime tag, and the `verify` mirror moves
  `verify_runtime_version: v0.3.0` / `verify_runtime_tool_version: 0.3.0`; the
  composition `cli-tools.yaml` fixture follows. Runtime v0.3.0 brings the
  manifest-driven AGS palette refresh, the applied-appearance ledger, the
  shared serialized restart/confirm lane and the clipboard namespace migration
  (REQ-002/BUG-006), which match the final all-standalone topology this engine
  already provisions.
- **No other pin moves:** `ags-platform v0.3.0`, `contracts v0.3.0`,
  `dotfiles-assets v0.6.2`, `csg v0.2.1`, `weg v0.2.0`, `itr v0.2.0` and
  `tpr v0.1.0` are unchanged.

### Notes

- No host provision, no push/publish, and no `dotfiles-v3`, assets, ags-apps or
  app-repo edits. The composition follow-up is the engine pin `v0.1.23` plus
  its `cli-tools` runtime entry at `v0.3.0`.

## [0.1.22] - 2026-10-28

### Added

- **`tpr` (theme-producer v0.1.0) as the opt-in palette producer (REQ-010):**
  the `cli_tools` role pins `theme-producer` (`v0.1.0`) alongside csg/weg/itr,
  installs the `tpr` console script, and builds its three images
  (`tpr-base`, `tpr-matugen`, `tpr-native`) at the pin. The env-tag build loop
  is now per-tool (`cli_tools_image_tag_env_keys`): csg keeps
  `COLORSCHEME__CONTAINER__IMAGE_TAG`, tpr gets
  `THEME__CONTAINER__IMAGE_TAG`, and the value is always `{{ item.tag }}`.
- **`tpr-settings.toml.j2`:** renders the native engine, container runtime,
  `tpr` image prefix, the pin (default `v0.1.0`), a 300 s timeout and a 512 MiB
  limit, with output under the XDG cache and `apply_to_terminal = false` (the
  runtime applies sequences). `theme-producer` joins the settings config dirs
  and the managed XDG config links, so `~/.config/theme-producer` points at the
  spine the runtime discovers.
- **Pinned tpr template catalog:** the `assets` role copies
  `<install>/cli-tools/theme-producer/<tag>/src/theme_producer/defaults/templates`
  to `config/theme-producer/templates` (the path `TprAdapter` reads) and fails
  loud when the pinned checkout is missing.
- **Verify coverage for tpr:** version `v0.1.0`, checkout + pin, the three
  engine-qualified images, the console script, the rendered settings file, the
  non-empty template catalog, and the recorded invocation contract `0.4.0`
  (tpr v0.1.0's `--version` prints only the package version).
- **Runtime palette-producer switch:** `runtime_palette_producer` (default
  `csg`) is written to `~/.config/environment.d/10-dotfiles-runtime.conf` and
  the daemon unit's `Environment=` line, so the AGS wallpaper selector and the
  daemon see the same value. Activating tpr is one var change
  (`-e runtime_palette_producer=tpr` or `RUNTIME_PALETTE_PRODUCER=tpr`); the
  default stays csg.

### Changed

- **Fixture composition mirrors the tpr pin:** `cli-tools.yaml`, `assets.yaml`
  (new `tpr-template` `AssetKind`) and `filesystem.yaml` carry the new entry
  and spine dirs; the csg/weg/itr settings remain byte-identical.

## [0.1.21] - 2026-10-28

### Added

- **Seven-app all-standalone fixture and execution proof (REQ-008):**
  `tests/fixtures/ags-apps/app-list/all-standalone.apps.yaml` models the final
  composition exactly — `bar`, `notifications`, `capture`, `clipboard`,
  `wallpaper-selector`, `icme`, `btop-theme-studio`, all `owner: standalone`.
  A real `ansible-playbook` run installs all seven tags under
  `<install>/apps/<installDir>/<tag>`, creates the ONE shared
  `<install>/apps/node_modules/ags-platform` shortcut, asserts every
  config/spine/XDG/bin/launcher surface, the bar's palette pointer and
  platform-produced icons, the always-on process set, rollback and tag-bump
  immutability.
- **Verbatim assets v0.6.2 autostart fixture:** the lock-routed autostart
  corpus (`ags`, `notifications`, `capture`, `clipboard` once each;
  on-demand apps absent) now drives the installer/verify autostart assertions.

### Changed

- **`ags_apps_units` is the ONLY AGS app installer (AD-31/AD-32/AD-37):** the
  role now requires every app-list entry to be `owner: standalone` (a legacy
  entry fails loud instead of shipping with no owner) and owns every immutable
  tag plus its config/spine/XDG/bin/launcher surfaces. The shared platform
  resolver is now only `<install>/apps/node_modules/ags-platform`; the
  `ags_platform` role no longer creates the obsolete
  `<install>/config/node_modules` shortcut.
- **Legacy AGS ownership retired:** the `ags_apps` monorepo role and
  `ags-apps.yaml` playbook are deleted, along with their pin and tests.
  `cli_tools` no longer renders per-app AGS launchers; `gui_tools` no longer
  tracks an AGS instance list or starts/quits app instances; `config_links` no
  longer exposes AGS basenames; `compositor_configs` no longer generates or
  validates an AGS `icons.json`. Each surface has exactly one owner.
- **Generic launcher keeps the existing toggle/request behavior:** warm presses
  use the app's `ags request toggle` response ("ok") or fall back to
  `ags toggle` on the instance/config-derived window name (capture,
  wallpaper-selector, icme, btop-theme-studio); cold starts go through
  `ags-run-locked`, then reveal a start-hidden overlay through `request show`
  (clipboard). `capture-ui`, `clipboard-ui`, `wallpaper-selector-ui`,
  `icon-color-mapping-editor` and `btop-theme-studio` are rendered from the
  app-list `launcher` field, and the always-on bar/notifications are started by
  the installer.
- **Bootstrap order:** `gui-tools` now runs before `ags-apps-units` so dunst is
  stopped/masked before the notifications overlay starts; the retired
  `ags-apps` import is gone.
- **Assets pin moves to `v0.6.2`** (launch-lock autostart + clipboard rename)
  in every `*_assets_pinned_tag` mirror, the fixture manifest and the program
  tuple's `dotfiles-assets` leg.
- **Bar state migration expectations:** the standalone bar tag (v0.1.1) carries
  `colors.css` as a symlink to the runtime-owned
  `$XDG_STATE_HOME/dotfiles/current/colors.gtk.css` and the one produced
  `icons.json`; the role verifies both through `<install>/config/ags` and never
  writes into the tag.

### Notes

- No host provision, no push/publish, and no `dotfiles-v3`/assets/app-repo
  edits. The composition must flip all seven entries, bump its assets pin to
  `v0.6.2` and its engine pin to `v0.1.21` (and bar to `v0.1.1`) in its own
  cutover.
- `make gates`, `make ci-gates-parity` and `make build` are green; the release
  tag is local-only.

## [0.1.20] - 2026-10-27

### Added

- **Clipboard cutover fixture and role proof (REQ-008):**
  `tests/fixtures/ags-apps/app-list/clipboard.apps.yaml` models the v3
  follow-up entry (`app`/`instance` `clipboard`, `ags-clipboard` config/spine/
  XDG surfaces, `clipboard-ui` launcher, `clipboard` autostart). The
  `ags_apps_units` execution test installs that standalone unit through a real
  `ansible-playbook` run, asserts the immutable tag, spine/XDG links, the
  locked `clipboard-ui` launcher (instance, window, dir, log) and that the
  legacy `ags-hypr-pano`/`hypr-pano-ui` surfaces are not created.

### Changed

- **Provisioned launcher renamed to `clipboard-ui` (REQ-008):** the
  `cli_tools` template that shipped as `hypr-pano-ui` now renders the clipboard
  pilot — instance `clipboard`, window `clipboard-window`, dir
  `~/.config/ags-clipboard`, log `~/.local/state/ags/clipboard.log`, cold start
  through `ags-run-locked --expect-instance clipboard`, warm
  `ags request toggle`. Its install task keys on the `clipboard` app id, so it
  skips once the composition marks the entry standalone.
- **Clipboard surfaces renamed in the legacy roles (REQ-008):** `gui_tools`
  carries the `clipboard` on-demand instance instead of `hypr-pano`;
  `config_links` exposes `ags-clipboard` instead of `ags-hypr-pano`; and the
  `verify` mirror asserts `clipboard-ui` plus the `ags-clipboard` managed link.
  The old `ags_apps` monorepo role still owns only `owner: legacy` entries and
  its legacy live-pano link is gated on the old `hypr-pano` id, so a
  `clipboard` standalone entry is left entirely to `ags_apps_units`.
- **No app-list flip, no host provisioning and no assets pin move:** all seven
  `dotfiles-v3` entries remain unchanged in this engine release; the clipboard
  entry flip, `dotfiles-assets v0.6.2` pin and engine `v0.1.20` pin are the
  composition follow-up.

## [0.1.19] - 2026-10-27

### Changed

- **Adoption program tuple activated (`ags-apps` `v0.5.0` + `ags-platform`
  `v0.3.0`):** the legacy monorepo deployment now installs `ags-apps v0.5.0`,
  the adoption release that adds every app's `app.manifest.json` and the live
  `palette-refresh` handlers while keeping the existing app directories and the
  `hypr-pano` name. The `ags_platform` role installs `v0.3.0`, and the legacy
  per-unit resolution shortcut plus the shared
  `<install>/config/node_modules/ags-platform` shortcut resolve that same
  tuple. All seven composition entries remain `owner: legacy`, so `ags_apps`
  is still the only active owner and the new `ags_apps_units` role stays a
  no-op.
- **Verify/pin mirrors (REQ-008):** `verify_ags_apps_version` moves to
  `v0.5.0`; `verify_ags_platform_version` and
  `verify_ags_apps_platform_version` move to `v0.3.0`. The pin-mirror tests
  now assert the platform role, legacy shortcut and both verify mirrors agree,
  and the verify fixture seeds the `v0.3.0` platform unit/pin.

### Notes

- No app cutover, no `dotfiles-v3` change, no hypr-pano rename and no runtime
  pin move (`dotfiles-runtime` stays `v0.2.3`).
- `ags-apps v0.5.0` and `ags-platform v0.3.0` are local-only tags. The engine
  gates exercise them through pre-seeded fixtures/checkouts only (the role
  clones are presence-guarded); they never fetch the tags.

## [0.1.18] - 2026-10-27

### Added

- **Generic per-app AGS install/cutover role (REQ-008; AD-31/AD-32/AD-37):**
  `ags_apps_units` reads the composition's single `apps.yaml` +
  `program-tuple.yaml`, validates the one-owner partition and acts only on
  `owner: standalone`. It installs each app at
  `<install>/apps/<installDir>/<tag>/`, creates the one shared
  `<install>/apps/node_modules/ags-platform` shortcut, quiesces the old
  instance, repoints spine/XDG/bin links and the optional launcher, starts
  through the launch lock, then verifies identity, manifest, handler and every
  ownership surface; a failure restores the previous links and restarts the old
  instance. Installed tags are never written after install.
- **Shared `ags-run-locked` wrapper:** `cli_tools` installs the per-user lock
  helper and every provisioned launcher plus the gui_tools always-on start
  paths route cold `ags run` through it. `ags request`/`toggle` remain
  unlocked because they do not bundle.

### Changed

- **One-owner filters on the legacy roles (REQ-008):** `ags_apps` now deploys
  only `owner: legacy` entries and is a complete no-op on an all-standalone
  list; `config_links`, `gui_tools` and `cli_tools` consume the same list so a
  standalone app's XDG/bin/launcher/process surfaces are not also written by
  the legacy path. The current all-legacy composition behaves exactly as
  before. The CLI `manifests` check deliberately skips the two composition
  data records (`apps.yaml`, `program-tuple.yaml`).
- **Verify mirrors the new topology (REQ-008):** the verify role partitions the
  same app list, asserts one owner and unique surfaces, checks the program
  tuple, and verifies every standalone unit/link/launcher/palette/icons/
  autostart/launch-lock surface. Generated `icons.json` skeletons drop out for
  standalone owners because the platform artifact is the single producer.

### Notes

- No real app cutover and no `dotfiles-v3` pin change: all seven composition
  entries remain `owner: legacy`, so the new playbook is dormant and the legacy
  roles keep their current pins (`ags-apps v0.4.3`, `ags-platform v0.2.0`).
  Moving a standalone entry waits for the adoption tuple/platform re-pin and
  the assets-owned autostart line.
- Fake-app fixtures are GUI-free; the execution suite covers legacy, mixed and
  all-standalone owner sets, the owner flip, tag immutability/tag bump, external
  state preservation and rollback.

## [0.1.17] - 2026-10-26

### Changed

- **`color-scheme-generator` pin `v0.2.1` (csg BUG-001):** container-mode
  `generate`/`show` now label their wrappers as csg-owned (`csg.managed`,
  `csg.session`, `csg.created_at`, `csg.timeout_seconds`, plus `csg.boot_id`
  when exposed) and run a best-effort sweep before image preflight. wrappers
  from a previous boot are removed immediately; same-boot wrappers only after
  their own timeout plus a 60 s grace. Young same-boot wrappers from a
  concurrent run, unlabelled/foreign containers, and wrappers with no parseable
  age are left untouched; list/inspect/remove failures are logged and never
  fail the requested palette run. The engine pins the tag in `cli_tools`, the
  assets csg-template mirror (`assets_csg_pinned_tag`), the settings rendered
  image tag (`settings_csg_image_tag`), `verify_csg_version`, and the fixture
  `cli-tools.yaml` + `assets.yaml` source. `verify_csg_contract_version` stays
  `0.2.0` (`csg --version` prints `0.2.1 contract 0.2.0`); the assets corpus
  pin stays `v0.6.1`.
- **`dotfiles-runtime` pin `v0.2.3` (runtime BUG-005):** an absent optional
  intent root is informational instead of degraded watch health. The optional
  `$XDG_CONFIG_HOME/dotfiles/desired.json` root reports `optional_absent` at
  INFO, only a required-root failure sets `failed_roots`/`degraded`,
  `watch-health.json` gains the additive `optional_absent` key under the
  unchanged `version: 1`, `inspect daemon`/`doctor` stay exit 0 while printing
  `OPTIONAL (absent, not watched)`, and `WatchCoordinator` retries once per
  burst when an optional root is absent. The engine's `cli_tools` mirror, the
  hand-maintained verify mirror (`verify_runtime_version` /
  `verify_runtime_tool_version`) and the fixture `cli-tools.yaml` move from
  `v0.2.2` to `v0.2.3`.

### Notes

- No assets-corpus, ags-apps, weg, itr or ags-platform pin moves; the assets
  tag stays `v0.6.1` and every `verify_*_contract_version` stays `0.2.0`.
- This release adds no engine-side runtime install pin. The host deploy and
  live verification are user-run after the `dotfiles-v3` `PIN-0116`
  re-provision.

## [0.1.16] - 2026-10-26

### Changed

- **`dotfiles-assets` pin `v0.6.1` (assets BUG-001):** the wlogout Logout tile
  now runs `uwsm stop` instead of `loginctl terminate-user $USER`, so logout
  stops the compositor unit and lets the SDDM helper exit normally instead of
  tearing down every user session (the `sddm-helper` SIGHUP crash behind the
  black VT; provision BUG-005). Every `*_assets_pinned_tag` mirror moves from
  `v0.6.0` to `v0.6.1` (assets, btop_config, compositor_configs,
  config_copies, display_manager, kitty_config, verify, wlogout_config,
  zsh_config), and the fixture composition manifest carries the same tag in
  `assets.tag` and its three checkout sources. The corpus is otherwise
  unchanged.
- **`dotfiles-runtime` pin `v0.2.2` (runtime BUG-003; BUG-004 retained):** the
  icon-contrast prefs reader now accepts its own canonical document at any
  entry count (four or more prefs round-trip instead of falling back to
  defaults), and BUG-004's btop-theme-studio skip stays so a wallpaper change
  does not discard unsaved studio edits. The engine's `cli_tools` mirror, the
  hand-maintained verify mirror (`verify_runtime_version` /
  `verify_runtime_tool_version`) and the fixture `cli-tools.yaml` move from
  `v0.2.0` to `v0.2.2`, locked by `TestVerifyRuntimePinMirror`.

### Fixed

- **Logout returns to the greeter instead of a black VT (provision BUG-005):**
  consuming assets `v0.6.1` ships the one-line `uwsm stop` logout action; the
  host acceptance (logout → greeter, then five logins) runs after the
  `dotfiles-v3` `PIN-0115` re-provision. This release adds no engine-side
  runtime install pin; the composition install pin remains in `dotfiles-v3`.

## [0.1.15] - 2026-10-26

### Changed

- **`dotfiles-runtime` pin `v0.2.0` (runtime BUG-001):** the runtime palette is
  mandatory — applying a scheme either generates a palette or fails with a
  traceable error and keeps the last-good state; `palette: null` is gone. The
  engine's `cli_tools` mirror and its hand-maintained verify mirror both move
  from `v0.1.0` to `v0.2.0` (`verify_runtime_version` /
  `verify_runtime_tool_version`), locked by `TestVerifyRuntimePinMirror`. The
  composition manifest (`dotfiles-v3/dotfiles/provisioning/cli-tools.yaml`) and
  `installer.pin` move in the same deploy in `PIN-0114`. No ags-apps or assets
  pin moves.

## [0.1.14] - 2026-10-26

### Changed

- **`ags-apps` pin `v0.4.3` (ags-apps BUG-002):** the wallpaper selector now
  collapses its drawer immediately on Apply instead of staying open over the
  wallpaper change; the apply completes and a palette error surfaces through
  the notification. The engine installs the monorepo unit at v0.4.3
  (`ags_apps_version`) and the verify mirror (`verify_ags_apps_version`)
  follows, locked by `TestVerifyAgsAppsPinMirror`. No runtime or assets pin
  moves.

## [0.1.13] - 2026-10-26

### Fixed

- **SDDM's Wayland greeter had no compositor (BUG-004):** the rendered
  `/etc/sddm.conf.d/10-dotfiles.conf` set `DisplayServer=wayland` while none of
  `weston`/`kwin_wayland`/`cage`/`sway`/`wayfire`/`labwc` was installed. The
  greeter display server could not start, so SDDM silently fell back to
  `DisplayServer=x11-user` on every login, the session got a new VT, and it was
  torn down ~90 s later (`Session started false`; 4 fallbacks on the
  2026-10-26 boot). The role now installs `weston`, renders
  `[Wayland] CompositorCommand=weston --shell=kiosk` from the assets v0.6.0
  template (`req-006`), and fails closed with a `command -v weston` preflight
  instead of accepting the fallback. The Pixie theme is pinned to the tested
  commit `1e1a8637` (was the moving `main`) and the `interval: 5000`
  login-timeout patch now fails if the pattern is absent or duplicated. `verify`
  statically asserts weston, the Wayland config lines, the Pixie HEAD and the
  applied patch (it never restarts SDDM). Every `*_assets_pinned_tag` mirror
  moves to v0.6.0. The greeter change takes effect after the next host
  provision + reboot.

## [0.1.12] - 2026-10-25

### Fixed

- **`ags-apps` pin `v0.4.2` (ags-apps BUG-001):** the wallpaper-selector
  rendered every PNG card in black & white — gdk-pixbuf's JPEG writer
  mishandles 4-channel (RGBA) pixbuf buffers, so all disk thumbnails derived
  from `.png` sources stored fully desaturated jpegs that kept re-hitting
  forever (the cache key counts path+mtime+size, which never move). ags-apps
  `49adc30`/`v0.4.2` flattens RGBA onto an opaque 3-channel pixbuf over black
  before the save and bumps the thumb-cache entry format to v2, so the
  poisoned entries fall out on the first open of the fixed build. The verify
  mirror (`verify_ags_apps_version`) moves to v0.4.2 with the pin.

## [0.1.11] - 2026-10-24

### Fixed

- **`power-options` kept the old profile in memory (v0.1.10 regression):** the
  daemon reads profile TOMLs at startup; `refresh-full` alone left Powersave
  blocking Bluetooth after the file rewrite. The role now restarts
  `power-options.service` after a change, then refreshes. The marker content
  carries `policy_version = 2`, so upgrading a host whose TOMLs are already
  false still restarts the daemon once. Verified live after restart: Powersave
  keeps `rfkill` unblocked.

## [0.1.10] - 2026-10-24

### Added

- **`power_options` role (REQ-003):** `power-options-daemon` ships
  `block_bt = true` in Powersave/Powersave++/Balanced, so switching profiles
  soft-blocked Bluetooth. The role rewrites `block_bt` to false in those three
  profiles, refreshes the active profile only when a file changed, and writes
  `/etc/power-options/.dotfiles-bt-ok` as the applied marker. It is a no-op when
  `/etc/power-options/profiles` is absent (non-Arch). `verify` reads the three
  profiles and fails if any still blocks Bluetooth; it skips when the marker is
  absent.

## [0.1.9] - 2026-10-24

### Fixed

- **Installed wheel dropped `inventory/group_vars` (BUG-002):** the source kept
  group_vars at `ansible/group_vars` with an `inventory/group_vars` symlink; the
  sdist/wheel build silently dropped the symlink, so the installed engine's
  `verify` lost `container_runtime_engine` and `shell`. The canonical files now
  live in the real `ansible/inventory/group_vars/` directory, and `make build`
  runs `scripts/check-wheel-contents.py`, which fails if the wheel lacks the
  inventory or any group_vars file.

## [0.1.8] - 2026-10-23

### Fixed

- **`runtime-seed` ran a deleted source tree (BUG-001):** the playbook still invoked
  `uv run --directory {{ composition_root }}/src/runtime`, which the composition deleted in
  REQ-002, so a fresh bootstrap would fail after `cli_tools`. It now runs the installed pinned
  `{{ runtime_seed_bin_dir }}/dotfiles-runtime` (the same uv-bin-dir resolution as
  `cli_tools_bin_dir` / `runtime_daemon_bin_dir`). No `composition_root` requirement remains in
  the seed play. A unit test locks the argv and the absence of the source path.

## [0.1.7] - 2026-10-23

### Changed

- **`dotfiles-runtime` is a pinned CLI entry (REQ-002):** the runtime was extracted to
  `RandomGenericUsername/dotfiles-runtime` and tagged `v0.1.0`. The `cli_tools` role mirror now
  carries `{repo, tag}` for it, so all four CLI entries are pinned and the source-path loop
  selects nothing. `verify` adds `dotfiles-runtime` to `verify_cli_tools` and asserts the
  tag-bearing checkout, the `pinned` record and `dotfiles-runtime version` = `0.1.0`. The
  source-path install/upgrade branch and its tasks remain as the extension point for a future
  in-repo tool. The composition's `installer.pin` bump and `src/runtime/` deletion land in
  `dotfiles-v3`.

## [0.1.6] - 2026-10-23

### Fixed

- **`verify` ags-apps pin mirror (v0.1.5 regression):** `ags_apps_version` advanced to `v0.4.1`
  but `verify_ags_apps_version` stayed at `v0.4.0`, so the first post-apply verify failed on the
  live-bar symlink assertion. The mirror is now `v0.4.1`; a parity test
  (`TestVerifyAgsAppsPinMirror`) locks both the unit and platform versions to the `ags_apps` role.

## [0.1.5] - 2026-10-23

### Fixed

- **Bootstrap failure in the R-14 rendered-unit assert (v0.1.4 regression):** the `that:` string
  contained literal `{%`/`%}`, which Ansible parsed as a Jinja block before evaluating and failed
  with `tag name expected` / `CapturedExceptionMarker`. The assert now uses the `[{]%` and `%[}]`
  character classes, which match the same delimiters without spelling them out. Verified:
  `ansible-playbook ansible/playbooks/runtime-daemon.yaml` → `failed=0`; unit tests `32 passed`.

## [0.1.4] - 2026-10-23

### Fixed

- **btop integration test seam (R-07):** the direct `btop-config.yaml` run now passes
  `composition_root`, which the legacy active-theme migration stat reads. Test-only fix; the
  v0.1.3 role behavior is unchanged. `pytest tests/integration/test_btop_theme_deployment_e2e.py
  -q` → `2 passed`.

## [0.1.3] - 2026-10-23

### Changed

- **btop active-theme is host state in the install spine (R-07):** `btop_config` reads
  `<install>/config/btop/active-theme` instead of `dotfiles/config/btop/active-theme`. A
  pre-R-07 composition file is used once to seed the spine, so an existing selection survives the
  migration. The composition repo no longer authors a `dotfiles/config/` tree.
- **`ags-apps` pin `v0.4.1`:** the btop studio now writes the active theme through
  `activeThemePath()` into the install spine (`<install>/config/btop/active-theme`), matching the
  role. `make btop-theme-studio-tests` is green in the studio repo.

## [0.1.2] - 2026-10-22

### Added

- **Stale uv-tool metadata assert (R-14):** after the force re-installs, `cli_tools` scans every
  `direct_url.json` under the uv tool root and fails naming any `file://` checkout that no longer
  exists. The force install is the repair; the assert proves a package-tree move cannot leave a
  console script that starts and then dies with `ModuleNotFoundError`.
- **Rendered daemon unit assert (R-14):** `runtime_daemon` slurps the deployed unit and fails if
  `ExecStart` carries an unresolved `{%`/`%}` or a swallowed `#` continuation (the
  `start-limit-hit` trap). Check-mode safe; the existing `reset-failed` remains before enable/start.

## [0.1.1] - 2026-10-22

Engine hardening from the assets-split residual ledger. No corpus or runtime behavior change.

### Added

- **Self-contained wheel (R-15):** `ansible/` ships as package data under
  `provisioning/_ansible` (hatch wheel `force-include`); `cli/main.py` resolves it through
  `importlib.resources` and keeps the repo-root `ansible/` fallback for editable checkouts.
  `uv tool install git+…@v0.1.1` now resolves every playbook/inventory/config path without a
  checkout. Child `ansible`/`ansible-playbook` lookups also prepend the interpreter's bin dir
  (uv exposes only the project entry point on the tool bin dir), so the tool runs playbooks with
  no ansible-core scripts installed globally.
- **Engine-pin assertion in verify (R-17):** `verify --expected-engine-tag vX.Y.Z` forwards the
  role's `expected_engine_tag` extra-var, runs `dotfiles-provision --output-format plain version`
  and fails when it differs from the composition's `installer.pin`; both tasks are `engine`-tagged
  and check-mode safe. Empty by default for hand-run development verifies.
- **`make assets-parity` + CI job (R-01):** clone `dotfiles-assets` at the pinned tag, export
  `DOTFILES_ASSETS_REPO` / `DOTFILES_ASSETS_TEMPLATES_DIR`, run the AD-8.4 parity module, and fail
  on any skip or clone failure (fail-closed). Declared in `CI_ONLY_EXEMPT`, so `gates-ci` keeps its
  five members.
- **`reset-failed` before daemon enable/start (R-14):** the runtime daemon unit is cleared of a
  previous `start-limit-hit` before `systemd` enable/start, manager-probe gated and check-safe.

### Fixed

- **`TestVerifyRuntime` fixture (R-02):** the synthetic machine already carries the pinned
  `cli-tools/{csg,weg,itr}/<tag>/` checkouts, `pinned` records and contract handshake stubs added
  in `e11daa4`; this release also repairs the WEG negative-lock stub so it fails on `weg info`
  while still reporting the pinned `--version`. The full class remains a developer
  `make test-integration` run and R-02 stays open: it executes the whole verify role per test and
  exceeds the residual sweep's five-minute budget, so no green execution is claimed here.

## [0.1.0] - 2026-10-22

First release. The engine content is the in-tree provisioning project imported from
`dotfiles-v3` (`ansible/`, `src/provisioning/`, `tests/`), history preserved.

### Added

- The provisioning engine at the repo root: 21 Ansible roles, 23 playbooks, the hexagonal Python
  orchestrator (`plan` / `apply` / `verify` / `bootstrap`), and the seam contract that wires them.
- The **composition seam** (AD-17): `--manifests-dir`, `--composition-root` and `--inventory`
  resolved once by the CLI and passed to Ansible as `manifests_dir` / `composition_root`
  extra-vars. The read-only `manifests` command resolves every manifest through the real reader.
- `tests/support.py` and `tests/fixtures/composition/`: the moved unit tests resolve the
  composition from a byte-copied fixture (or `$DOTFILES_COMPOSITION_ROOT`), never from a dotfiles
  checkout above the engine.
- `tests/unit/test_composition_seam.py`: the executable seam guard (external manifests dir, loud
  failures, and a static scan proving no YAML value or Jinja template derives from
  `playbook_dir`).
- Repo harness copied byte-for-byte from `mu`: `scripts/worktree-guard.sh`, `skills-lock.json`,
  `_bmad/`, `.agents/skills/`, `.opencode/`, `tickets/_template/`, `tickets/_fixtures/`,
  `tickets/LIFECYCLE.md`.
- `Makefile` fresh-clone verbs (`sync`, `test`, `test-integration`, `lint`, `format`, `hermetic`,
  `lock-check`, `docs-check`, `gates`, `gates-ci`, `build`, `install`, `clean`,
  `ci-gates-parity`), `.github/workflows/gates.yml`, and `scripts/ci-gates-parity.py`.
- MIT `LICENSE`, `README.md`, `AGENTS.md`, `CLAUDE.md` symlink, ticket `REQ-001-repo-birth`, and
  the OpenSpec change `repo-birth` plus the `repo-harness` spec.

### Changed

- Every `{{ playbook_dir }}/../../../..` repo-root derivation is gone: `btop_config` and
  `cli_tools` read the seam, `runtime-seed` runs the composition's runtime through
  `composition_root`, and the pinned-asset roles (`assets`, `compositor_configs`,
  `config_copies`, `gui_tools`, `zsh_config`, `wlogout_config`) read their checkouts instead.
- `pyproject.toml`: release metadata (`readme`, license classifier) and an sdist `only-include`
  that keeps the harness trees out while shipping `ansible/` for source installs.
- Tests that asserted the composition's provisioning-shape gate or `bootstrap.sh` were retired
  from this repo (they belong to `dotfiles-v3`); the manifest-parity tests now read the fixture.
