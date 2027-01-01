# KACS OS — STEP 05.2 Complete UI Design Specification and Decision Finalization

> **Date:** 2027-01-01
> **Task scope:** Documentation and design-decision finalization only. No implementation was started.
> **Required documents read in full:** `OS_FRONTEND_UPDATE.md`, `docs/UI_AUDIT.md`, `docs/UI_DESIGN_DECISIONS.md` (previous STEP 05.2 pass), and `PROGRESS.md`.
> **Restrictions observed:** No source-code changes. No package installation or removal. No theme, icon, or font installation. No wallpaper application. No compositor, panel, or shortcut modification. No ISO rebuild. No XFCE replacement. No boot or AI runtime changes.
> **Evidence method:** Repository inspection, existing build/VM evidence, and read-only inspection of the WSL2 `kacs-build` chroot. Package metadata was read only; installs were simulated, not executed. No VM was booted and no performance benchmark was run in this step.
> **Status of decisions:** All recommendations in this document are proposals, not approvals. No approval gate is closed.
> **Recommendation for STEP 05.3:** **BLOCKED until the approvals in §21 are given and the baseline measurements in §17/§22 are captured.** The technical design supports a bounded, XFCE-only GO after those gates close.
>
> **Document map:** Sections 1–24 are the primary detailed KACS UI design reference. Appendix A is the baseline inventory. Appendix B records evidence, restrictions, and limitations. `docs/UI_AUDIT.md` remains the STEP 05.1 architecture/compatibility audit; `PROGRESS.md` tracks status.

---

## 1. Design Philosophy

KACS OS = **Kali Linux functionality + modern desktop experience + KACS identity**.

The desktop must:

- Look like KACS OS, not default Kali Linux.
- Preserve Kali Linux underneath.
- Keep XFCE as the desktop foundation and keep Xorg and LightDM for this phase.
- Stay lightweight and responsive on modest hardware.
- Avoid unnecessary packages, background services, daemons, and duplicate utilities.
- Never sacrifice existing functionality for visual appearance.
- Keep changes reversible, packaged reproducibly through the existing live-build variant, and validated in a real desktop session.

This is a visual and interaction-layer transformation, not a new operating-system architecture. It uses supported XFCE, GTK, Qt, LightDM greeter, icon-theme, and xfwm4 extension points. It does not replace XFCE, the panel, Thunar, the launcher framework, or the display manager, and does not introduce a new shell.

Visual references are limited to a restrained modern desktop language: Windows-style shortcut familiarity, refined macOS-like visual clarity, and lightweight Liquid Glass-inspired surfaces. All branding, artwork, themes, and icons must remain KACS or properly licensed third-party assets; do not copy Kali, Windows, or Apple branding.

Design rules:

1. **Preserve before changing.** Record the baseline and a rollback path before any edit.
2. **Use the existing component.** Customize XFCE panel, Whisker, xfwm4, GTK, Qt, Thunar, qterminal, notifyd, and LightDM rather than replacing them.
3. **No duplicate utilities.** No new launcher framework, dock, terminal, file manager, network manager, power manager, notification daemon, tray host, or control center.
4. **No hard-coded catalogues.** Launchers read installed `.desktop` entries; desktop controls use existing services and hardware availability.
5. **Lightweight by default.** Solid surfaces first; blur disabled; no continuous animation; no new background services.
6. **Readable and accessible.** Contrast, focus visibility, keyboard operation, scaling, and reduced motion are acceptance requirements, not decoration.
7. **Explicit approval gates.** Recommendations are not approvals. Packages, wallpaper, derived assets, compositor/blur, fonts, and icon changes need the decisions listed in §21.
8. **Do not continue past a regression.** Revert a change that breaks login, panel, window management, shortcuts, or application launch before proceeding.

Out of scope for this phase: boot/GRUB/Plymouth changes, installer or its LightDM guard changes, storage/persistence changes, NetworkManager or package-management behavior changes, AI runtime/KACS-AR changes, a new desktop shell or Tauri integration, Wayland migration, ISO rebuilds, and any package installation without approval.

---

## 2. Brand Identity

### 2.1 Source assets and preservation

All original KACS assets live under `Assest/` (exact spelling; ADR-017). Originals are the source of truth and must remain byte-for-byte unchanged. Do not rename, move, overwrite, recolor, crop, or replace them as part of theme integration.

| Asset | Format / dimensions / size | SHA-256 | Intended use and status |
|---|---|---|---|
| `Assest/icon.png` | PNG, 1024×1024, 1,121,410 bytes | `e8b9144f7659fa1a2c69db364fdc5ac46f26e40fd38139fa89506b621d11dbb7` | Primary brand mark; app/menu icon source. Existing build copies it to `/usr/share/icons/hicolor/1024x1024/apps/kacs.png`. Original preserved. |
| `Assest/icon.ico` | ICO, 32×32, 4,286 bytes | `e201a09ef53c79f66c862296ffcefc947c4bfbfa731690f92f6a0976fc1fd275` | Application/desktop icon candidate; only 32×32 supplied. Leave unchanged; not needed for Linux icon theme derivation. |
| `Assest/Wallpaper/Default.jpeg` | JPEG, 1344×756, 225,243 bytes | `8c959fd022f80bba24beabcfcf5d4946d0636d1c4191e1364383ffa3b83a9363` | Proposed default desktop/greeter wallpaper, subject to rights confirmation (OQ-018) and explicit approval. Not applied. |
| `Assest/Wallpaper/01.jpeg`–`04.jpeg` | JPEG, 1344×756, 398,821–489,843 bytes | Recorded in `ASSET_MANIFEST.md` | Alternate wallpapers. Staged unmodified under `/usr/share/kacs/assets/wallpapers/`; not applied. |
| `Assest/Boot/Bootpage.jpeg`, `grub-background.jpeg` | JPEG, 1344×756 | Recorded in `ASSET_MANIFEST.md` | Existing boot/Plymouth/GRUB branding. Out of scope; do not change. |
| `Assest/banner.jpeg` | JPEG, 1344×756 | Recorded in `ASSET_MANIFEST.md` | Documentation banner. Out of scope. Text wording differs from product identity (OQ-019); do not edit without approval. |
| `mark.png` | **Does not exist** | None | Legacy reference only. Do not assume or create it (OQ-019). |

Open asset questions remain open: OQ-018 (ownership/license/redistribution of `Assest/` artwork), OQ-019 (banner wording and missing `mark.png`; what to derive), and OQ-022 (10 assets present vs 11 expected in the original brief). No original asset rights are invented here.

`Assest/icon.png` contains the approved wolf-mark reference palette: white, dark navy, cyan, teal, and blue. Preserve its artwork and palette; do not tint or redraw it.

### 2.2 Brand colors and identity rules

- Primary brand identity is the existing KACS mark and its white/navy/cyan/teal/blue palette, used on dark `panel` surfaces.
- Core desktop surfaces are restrained dark neutrals (`void`, `panel`, `raised`, `line`). Color carries meaning: `cyan` for focus/selection/primary action, `teal` for success, `amber` for pending/approval, `red` for blocked/error/destructive, `ocean` for restrained launcher graphic accents. Status is always paired with text or an icon label.
- Typography uses a clear technical hierarchy: Exo 2 as future target where approved, Cantarell as immediate fallback, IBM Plex Mono for terminal/commands subject to license/source verification, Fira Code as fallback (§3, §16).
- Brand mark placement: app/menu button icon (Whisker button), desktop application icon (`kacs`), login screen logo/avatar position where the existing LightDM GTK greeter supports it, and the existing boot/GRUB/Plymouth surfaces. Do not paste logos over unrelated content areas or application windows.
- Do not copy Kali dragon/Kali wallpaper/Kali greeter branding into new KACS surfaces; keep Kali package defaults intact underneath and replace only the visible desktop treatment with approved KACS assets/themes.
- Do not introduce unrelated third-party brand artwork, icons, or wallpapers.
- Avoid generic Linux desktop appearance: coherent icon family, consistent radii/spacing/colors, restrained glass treatment, and a single dark desktop identity across panel, launcher, windows, notifications, Thunar, terminal, and login.

### 2.3 Derived asset policy

Derived assets are new files; originals never change. Every derived file requires explicit approval, a documented source and transformation, a new manifest entry with SHA-256/dimensions/byte size, and license/provenance notes.

Proposed derivatives (not created in this step):

1. **KACS icon size derivatives** from `Assest/icon.png`: PNG copies at 16×16, 24×24, 32×32, 48×48, 64×64, 128×128, 256×256, and 512×512, plus the existing 1024×1024 copy. Use high-quality downscaling, preserve aspect ratio/transparency/palette; no recolor, crop, or effects. Use the existing icon name `kacs` for both app icon and Whisker button (`button-icon=kacs`) so no separate brand artwork is needed.
2. **No `mark.png`** and no new logo. If a simplified light mark is ever needed, treat it as a separate approved asset with its own source/rights record.
3. **No derived wallpaper by default.** Use `Assest/Wallpaper/Default.jpeg` unmodified after approval with existing `image-style=5`; validate crop at 1280×800. If a 16:10 crop is required, create a separate approved file and manifest entry; never stretch the original.
4. **Derived xfwm4 window-frame assets** only if rounded window corners are approved. Derive from `Kali-Dark` theme assets with GPL-3.0+ notices, keep original Kali-Dark package files untouched, and validate shadows/hit areas.
5. **KACS icon overlay/theme files** contain only KACS mark mappings/aliases and documented config; they do not copy unrelated artwork without license notices.

All asset changes are blocked by OQ-018 rights confirmation and explicit approval in §21.

---

## 3. Design Tokens

### 3.1 Color system

Primary brand colors come from the existing mark and planned design system: white, dark navy, cyan, teal, and blue. Desktop surfaces are dark neutrals. All token values below are proposals; palette contrast values were measured from the hex values only (no UI was rendered).

| Token | Hex | Role | Measured contrast |
|---|---|---|---|
| `void` | `#000000` | Boot/deepest background only; not a replacement for actual panel surfaces | — |
| `panel` | `#0C1116` | Primary background, taskbar, window body, terminal background | Text `#F2F6F8` 17.44:1; muted `#8FA0AC` 7.04:1 |
| `raised` | `#162029` | Hover/active surfaces, cards, elevated menu rows, notification cards | Text 15.17:1; muted 6.12:1 |
| `line` | `#1E2A33` | 1 px borders, separators, dividers, secondary outlines | Structural non-text |
| `text` | `#F2F6F8` | Primary text and icons on dark surfaces | 17.44:1 on `panel`; 15.17:1 on `raised` |
| `muted` | `#8FA0AC` | Secondary text, metadata, timestamps, inactive labels | 7.04:1 on `panel`; 6.12:1 on `raised` |
| `cyan` | `#00CDF7` | Primary interactive accent: focus, selection, active indicator, primary button | 10.00:1 on `panel`; `panel` text on cyan 10.00:1 |
| `teal` | `#00CBAE` | Success/done/completed state | 9.17:1 on `panel` |
| `ocean` | `#0085A6` | Restrained launcher/graphic accent; not for normal text | 4.43:1 on `panel`; 4.28:1 on white; see restriction |
| `amber` | `#FFB547` | Pending/waiting for approval; attention state | 10.79:1 on `panel` |
| `red` | `#FF5C6C` | Blocked, error, destructive action | 6.32:1 on `panel` |

Accessibility restriction: `ocean` is below the 4.5:1 normal-text threshold on both `panel` and white, and `text` on `ocean` is 3.94:1. Use `cyan` for focus/selection/primary text on dark surfaces; restrict `ocean` to non-text accents or large graphics; never place body text on `ocean`.

Light-context fallback tokens (for light dialogs, light web content controls, or a retained light greeter surface):

| Token | Hex | Role | Measured contrast |
|---|---|---|---|
| `light-surface` | `#FFFFFF` | Light content background | Text `#0C1116` 18.96:1 |
| `light-text` | `#0C1116` | Primary text on light surfaces | 18.96:1 on white |
| `light-muted` | `#52616B` | Secondary text on light surfaces | 6.40:1 on white |
| `light-line` | `#D5DEE4` | Light borders and separators | Structural non-text |
| `light-accent` | `#006C87` | Focus/link accent on light surfaces | 6.01:1 on white |

State colors:

| State | Surface | Text / icon | Border / indicator | Notes |
|---|---|---|---|---|
| Default | `panel` | `text` | `line` if a boundary is needed | Calm baseline |
| Hover | `raised` | `text` | `line`; optional white 4% highlight | 120 ms ease-out; pointer/feedback only |
| Active / selected | `raised` | `text` or `cyan` | 5 px `cyan` marker (taskbar/app tile); 2 px `cyan` selection outline where appropriate | Never colour alone: active window also has state/title/tooltip |
| Focus visible | Existing surface | `text` | 2 px `cyan` outline with 2 px offset on dark; 2 px `light-accent` on light | Must remain visible in keyboard navigation; do not remove outlines |
| Pressed | `raised` + subtle `cyan` 10% overlay | `text` | `cyan` marker/outline | Keep contrast readable |
| Success | `panel`/`raised` | `teal` with text label/icon | `teal` accent | Pair with text/icon, not colour alone |
| Warning / pending | `panel`/`raised` | `amber` with text label/icon | `amber` accent | Used for approval/pending states, later KACS UI |
| Error / destructive | `panel`/`raised` | `red` with text label/icon | `red` accent/outline | Pair with explicit action text; destructive actions require text confirmation |
| Disabled | `panel`/`raised` | `muted` at reduced emphasis (about 50% opacity) | `line` at low emphasis | Must remain recognizable; not used for essential information; no hover/focus action |

Color rules: status is always paired with text, shape, or icon label. Do not rely on colour alone for active/running/approval/error states. Keep readable contrast in dark and light contexts. Do not add extra accent colors without approval.

### 3.2 Typography hierarchy

Font stacks:

- UI: `"Exo 2", "Cantarell", sans-serif`. Recommended default now: **Cantarell** (installed); Exo 2 only after an approved pinned source (§16, §21).
- Monospace: `"IBM Plex Mono", "Fira Code", monospace`. Recommended: **IBM Plex Mono**, subject to license/source verification; fallback `Fira Code` (current).

| Role | Proposed size / weight | Line height | Use |
|---|---|---|---|
| Display | 32 px / 600 | 1.2 | Login/brand heading, large empty states (limited use) |
| H1 | 24 px / 600 | 1.25 | Major headings, settings section titles |
| H2 | 18 px / 600 | 1.3 | Dialog/section headings, notification group titles |
| Title | 16 px / 600 | 1.3 | Menu/window/launcher titles |
| Body | 14–16 px / 400 | 1.4 | Primary UI text; target body 16 px where space permits |
| Label | 12–14 px / 500 | 1.25 | Controls, tabs, metadata labels |
| Caption / meta | 12 px / 400 | 1.3 | Timestamps, helper text, tooltips, status details |
| Monospace | 12–14 px / 400–500 | 1.4 | Terminal, commands, code, technical values |

XFCE mapping: XFCE settings use point sizes. Target UI font around 11 pt (about 14–15 px at 96 dpi, close to current Cantarell 11), WM title 9–10 pt SemiBold/Bold, panel clock/date 10–11 pt, monospace 10 pt. Keep Xft settings (`hintslight`, hinting 1, RGBA `rgb`, antialias on) unless a validated readability issue requires change. Exact point/px sizes must be checked in the VM at 96 dpi and on a scaled mode. Minimum normal text target is 12 px; avoid smaller text for essential controls.

### 3.3 Spacing scale

`4, 8, 12, 16, 24, 32, 48` px.

| Token | Value | Use |
|---|---|---|
| `space-1` | 4 px | Icon-to-label micro gap, panel inset |
| `space-2` | 8 px | Button inner gap, taskbar item gap, menu row padding |
| `space-3` | 12 px | Control padding, card gap |
| `space-4` | 16 px | Standard content padding, notification card padding |
| `space-5` | 24 px | Section gap, dialog margin |
| `space-6` | 32 px | Large layout gap |
| `space-7` | 48 px | Taskbar width / large screen margin |

### 3.4 Corner-radius scale

| Token | Value | Use |
|---|---|---|
| `radius-sm` | 4 px | Menu rows, search input, selection rows |
| `radius-md` | 8 px | Buttons, notification cards, context menus |
| `radius-tile` | 9 px | 32 px app tiles/launcher icons |
| `radius-lg` | 12 px | Windows, dialogs, launcher surface, internal glass cards (subject to implementation limits) |
| Outer taskbar corners | Square / flush | Taskbar must remain attached to the screen edge; only internal tiles/menus are rounded |

GTK CSS can round GTK widgets, menus, buttons, and notifications. It cannot round xfwm4 window frames; 12 px window corners require derived xfwm4 frame assets or a compositor feature, so the fallback is existing frame geometry with KACS colours until that asset gate is approved.

### 3.5 Shadow, elevation, border, and glass tokens

| Token | Value | Use |
|---|---|---|
| `elevation-0` | No shadow; 1 px `line` boundary only where needed | Taskbar attached to screen edge, flat rows |
| `elevation-1` | `0 4px 12px rgba(0,0,0,.35)` | Menus, notification cards, popovers |
| `elevation-2` | `0 20px 50px rgba(0,0,0,.45)` | Windows, dialogs (via xfwm4/compositor) |
| `elevation-3` | `0 24px 60px rgba(0,0,0,.50)` | Launcher/overlay surfaces (limited use) |
| `border-default` | 1 px solid `line` | Cards, menus, internal panel boundary |
| `border-glass` | 1 px `line` plus 1 px white 28% inner highlight on glass surfaces only | Restrained glass edge definition; never heavy glow |
| `glass-tint` | White 5–24% diagonal gradient on selected glass surfaces only | Launcher/panel accent, not content areas |
| `glass-opacity-default` | 100% solid `panel` | Performance-first default and fallback |
| `glass-opacity-optional` | 92% `panel` (range 88–92%) | Only with xfwm4 compositing and verified contrast |
| `blur` | **Disabled** | Optional future experiment only; see §8 and §20 |

### 3.6 Motion tokens

| Token | Value | Use |
|---|---|---|
| `motion-hover` | 120 ms ease-out | Hover/focus feedback |
| `motion-panel` | 180 ms ease-out | Launcher/panel menu open or close |
| `motion-reduced` | 0 ms or instant state change when the session requests reduced motion | Accessibility |

No continuous animation, pulsing glow, parallax, or high-cost transition. Animations are user-triggered and limited. Reduced-motion support is required where the toolkit exposes it; otherwise avoid relying on animation to communicate state.

---

## 4. Complete Desktop Layout

### 4.1 Screen composition

The desktop is the existing XFCE session (`xfdesktop4` background/icons, `xfce4-panel`, `xfwm4`, `xfce4-whiskermenu-plugin`, `xfce4-notifyd`, LightDM greeter). Nothing is replaced. The visual layout is:

```text
+--------------------------------------------------+---+
|  Desktop area (wallpaper + desktop icons)        | T |  T = right-edge taskbar
|                                                  | A |     48 px wide, full height,
|      +------------------------------+            | S |     attached to right edge
|      |  Active window               |            | K |
|      |  (max width = screen - 48)   |            | B |
|      +------------------------------+            | A |
|                                                  | R |
|  Notifications (top-right of work area,          |   |
|  left of taskbar)                                |   |
+--------------------------------------------------+---+
|  LightDM greeter is a separate full-screen surface        |
+---------------------------------------------------------+
```

| Region | Specification |
|---|---|
| Right edge | Dedicated taskbar attached directly to the right screen boundary; full height; 48 px wide; no external right gap (§5) |
| Desktop area | Existing `xfdesktop4`; wallpaper and desktop icons; usable work area excludes the taskbar strut |
| Window work area | Screen width minus the attached taskbar width (48 px on the taskbar display); windows maximize to this work area through xfwm4 struts |
| Desktop icons | Existing Home, File System, removable media, Trash icons; style 2; 48 px; KACS icon theme; right-click menu preserved |
| Notifications | Modern cards in the top-right of the work area, left of the taskbar where the existing daemon/GTK theme allows; no overlap with the taskbar (§10) |
| Launcher | Whisker popup opens from the top of the taskbar into the work area; no clipping at 1280×800 (§6) |
| Workspaces | Four existing workspaces; existing pager in taskbar and keyboard shortcuts; no new overview utility |
| Login | Separate LightDM greeter surface before the session starts; unchanged login/session flow (§14) |

### 4.2 Wallpaper and desktop background

- Recommended wallpaper: `Assest/Wallpaper/Default.jpeg` (1344×756), used unmodified after rights confirmation and explicit approval (§20, §21). Do not apply in this step.
- Existing `xfce4-desktop.xml` uses `image-style=5` (zoom) for monitors `monitor0`–`monitor4`; keep this baseline style and validate composition/crop at 1280×800. Do not stretch or distort the image.
- Use the existing staged path `/usr/share/kacs/assets/wallpapers/Default.jpeg` after approval; do not overwrite originals or change boot/Plymouth/GRUB images.
- The desktop background must remain readable under desktop icons and notifications (dark text tokens are not expected on a light wallpaper; icons get labels/shadows from the existing GTK/desktop theme). Test contrast and icon labels on the selected wallpaper.
- Alternate wallpapers `01.jpeg`–`04.jpeg` remain staged alternatives; no new wallpaper artwork is proposed.

### 4.3 Desktop icons

- Keep `xfdesktop4` desktop icon behaviour: `style=2`, icon size 48 px, tooltip 64; Home, File System, removable media, Trash visible as baseline.
- Icons use the approved icon family (Flat-Remix-Blue-Dark plus KACS mark overlay initially; §11). Do not hide desktop icons or replace `xfdesktop4`.
- Right-click desktop menu, drag/drop, icon labels, mount/volume icons and file operations remain unchanged in behaviour; visual styling follows GTK/icon theme.
- Validate desktop icon labels at 1280×800 and with scaled fonts; avoid forcing a tiny icon size.

### 4.4 Windows, panels, and workspaces

- xfwm4 manages four workspaces (`workspace_count=4`), move/resize/maximize/tile, `Alt+Tab`, `easy_click=Super`, and existing window controls. Keep these baseline behaviours (§7, §15).
- Windows maximize to the work area excluding the right taskbar; the taskbar uses standard XFCE panel struts so no manual window-manager geometry override is planned.
- Multi-display: the taskbar attaches to the right edge of its selected monitor/primary display; per-display struts/work area must be validated. No single panel stretched across monitors is proposed; no new display daemon is added. Exact XFCE position tokens for right-edge vertical placement must be established in the VM before implementation.
- Taskbar, menus, notifications, and dialogs sit above normal windows in the existing XFCE stacking order. Lock screen/login remain separate LightDM/screensaver surfaces; do not change their stacking or login flow.
- 1280×800 is the primary VM test size. Scaled/HiDPI mode, one additional display configuration where available in QEMU, and a narrow-height check are required before effects are enabled.

### 4.5 Desktop states

| State | Expected appearance and behavior |
|---|---|
| Desktop idle | Wallpaper visible; desktop icons; taskbar attached at right with launcher/pinned items at top and system controls at bottom; no covering window |
| One active window | Window has active titlebar/focus treatment; taskbar active indicator visible; inactive windows have muted titlebar |
| Multiple windows | Tasklist shows grouped/icon-only running windows; active/hover states clear; window switch via Alt+Tab/Super+Tab remains |
| Maximized window | Fills work area only; taskbar remains visible and attached; restore returns previous geometry |
| Launcher open | Whisker popup over work area, not over the screen edge; search focus visible; Escape closes; favorites/categories preserved |
| Notification visible | Card stacked in work area, not under taskbar; dismiss action reachable; does not steal keyboard focus unnecessarily |
| Compositing unavailable/disabled | Solid `panel` taskbar, solid menus/cards, no blur, no transparency-dependent readability; desktop fully usable |
| Login/logout | LightDM greeter matches KACS identity where approved; password/session selection works; logout/re-login returns to same desktop |
| Multi-display | Taskbar attached to the selected display's right edge; per-display work area excludes taskbar; no clipping; validate in VM |

---

## 5. Right-Side Taskbar Specification

### 5.1 Edge-attached requirement (non-negotiable)

The taskbar must be **attached directly to the right edge of the display**. It must not look like a floating dock separated from the screen.

- Geometry: full-height vertical panel; width **48 px**; height **100%**; anchored at the right screen boundary with the outer edge flush against the screen edge and **zero external gap** on the right.
- No floating-dock appearance: no outer margin, no detached shadow gap against the right edge, no rounded outer corners lifting away from the screen. Outer top/bottom/right edges remain flush; only internal items, tiles, and popup surfaces use rounded corners.
- Dedicated translucent background surface that runs from the top edge to the bottom edge and reaches the right edge; a subtle 1 px inner (left) border may separate it from the work area, but the surface remains visually connected to the screen edge.
- Default surface is solid `panel` #0C1116. Optional translucency is a restrained `panel` 92% surface with 1 px `line` border and subtle inner highlight; blur is disabled by default and no heavy blur is allowed.
- xfwm4 struts reserve 48 px on the taskbar display; maximized windows fill the remaining work area (screen width minus 48 px). Exact xfconf `position` token for right-edge vertical placement must be established in the VM before implementation; the current baseline is a top panel with `p=6;x=0;y=0`, `length=100`, `size=34`, locked.
- Implementation uses the existing `xfce4-panel` (4.20.8) via a variant override of `/etc/xdg/xfce4/panel/default.xml` and GTK CSS/theme. No new dock, panel application, shell, or compositor is introduced.

### 5.2 Structure and plugin mapping

All 22 existing plugin IDs remain present. No plugin is deleted to make the vertical layout fit. Existing order `1`→`22` is the proposed vertical order, grouped functionally as follows:

| Region | Plugin IDs | Purpose |
|---|---|---|
| **Launcher / application area (top)** | `1` Whisker; `2` separator; `3` show desktop; `4` directory menu; `5` text-editor launcher; `6` browser launcher; `7` terminal/root-terminal/PowerShell launcher group | Application launcher, pinned applications, desktop shortcuts; all existing launcher items stay reachable |
| **Workspace control** | `8` separator; `9` pager; `10` separator | Four-workspace switching; existing pager retained |
| **Running applications / middle flexible area** | `11` tasklist; `12` expanding separator | Icon-only vertical running-window list; grows/shrinks with available height; active-window indication; overflow must remain usable |
| **System area (bottom)** | `13` cpugraph; `14` systray; `15` genmon VPN-IP; `16` pulseaudio; `17` notification; `18` power-manager; `19` clock; `20`, `21` separators; `22` actions | Status, network/volume/power, notifications, clock/date, lock/logout/session actions; grouped at bottom |

Application area requirements:

- Application launcher at the top (Whisker button with KACS mark; opens Whisker menu into the work area).
- Pinned applications: existing launchers (text editor, browser, terminal group) act as pinned applications.
- Running applications: existing tasklist (`show-labels=false`, `show-handle=false`, `grouping=1`, `middle-click=1`) provides icon-only running/grouped windows. Optional grouping is the existing tasklist grouping setting; no new grouping daemon.
- Active application indicator: `raised` button background plus a 5 px `cyan` marker/underline; running/inactive state uses a restrained indicator with tooltip text. State must not be conveyed by colour alone.
- Hover tooltips: existing XFCE panel/plugin tooltips show application/window names; verify labels are readable and not clipped.
- Keyboard-accessible navigation: Super tap (`xcape`) and Alt+F1 open Whisker; Whisker supports keyboard search/categories/Enter/Escape; Alt+Tab and Super+Tab keep existing window switching. No new global key daemon.

System area requirements:

| Control | Source (existing component) | Availability rule |
|---|---|---|
| Network status / Wi-Fi | NetworkManager applet (`nm-applet`) in existing systray; `nm-connection-editor` | Show existing applet; do not add a network service |
| Volume / audio | `xfce4-pulseaudio-plugin` (PipeWire pulse backend) | Existing plugin; opens existing audio controls |
| Battery status | `xfce4-power-manager` plugin | **Only when battery hardware is present**; no dummy battery indicator |
| Clock and date | Existing clock plugin | Show time and date where space permits; if the 48 px width clips a combined clock/date, keep time visible and date available by tooltip or supported compact layout; preserve date/time correctness |
| Notification access | Existing `notification-plugin` | Opens existing notification log/controls; no new daemon |
| Power and session controls | Existing `actions` plugin (lock/logout) and power-manager plugin/shutdown controls where available | Only enable hardware/session-supported entries; preserve lock/logout and current enabled items; no new power service |
| VPN IP indicator | Existing genmon plugin and Kali script | Keep existing diagnostic; validate width/polling; do not add service |
| CPU graph | Existing cpugraph plugin | Keep existing diagnostic; compact to fit 48 px or use approved fallback; do not delete |

Hardware-dependent controls such as battery, Bluetooth, display brightness, and night light must appear only when the actual system/hardware supports them. Do not show fake or permanent disabled hardware controls for unsupported devices. No new background service is added to discover or manage hardware in this phase.

### 5.3 Interaction model

| Interaction | Specification |
|---|---|
| Hover | Subtle `raised` background/highlight on tiles/buttons; cursor feedback; 120 ms motion; clear hover/focus distinction |
| Active highlight | Active window/app tile uses `raised` plus cyan 5 px marker; inactive states are readable and not colour-only |
| Click to launch | Launcher/pinned icons launch existing `.desktop` entries; no hard-coded app list |
| Click to focus | Tasklist icons focus/minimize/restore their existing window; middle-click preserve existing behaviour |
| Right-click context | Existing panel/plugin/application context menus preserved (minimize/maximize/close/workspace/panel settings); do not hijack menus |
| Keyboard access | Super/Alt+F1 launcher, Tab/arrow navigation inside Whisker/menus, Alt+Tab/Super+Tab window switching, existing workspace keys; visible focus outlines |
| Optional auto-hide | XFCE panel auto-hide may be offered as an optional user setting; **default off** so the attached taskbar remains visible; if enabled, reveal behavior and zero edge gap must be validated |
| Configurable icon size | Default 32 px target app tile size within 48 px panel; validate a supported compact size (for example 24/32 px) and panel-size relationship. Do not expose a setting that breaks 48 px struts without testing |
| Multi-display | Taskbar attaches to the right edge of its selected monitor; per-display struts/work area; verify no spanning across monitors and no detached gap; keep XFCE multi-display mechanisms |
| Window overlap | Taskbar remains visible above normal windows; dialogs/launcher/notifications open in the work area, not over the screen edge |

<!-- APPEND -->
