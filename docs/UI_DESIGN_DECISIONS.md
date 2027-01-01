# KACS OS — STEP 05 UI Design Specification and Implementation Decisions

> **Date:** 2027-01-01
> **Task scope:** STEP 05 desktop experience implementation on the existing Kali XFCE foundation.
> **Status:** Implemented in the `os/live-build/kali-config/variant-kacs/` overlay; ISO build and VM verification are tracked in `PROGRESS.md` and `build/output/`.
> **Constraints observed:** No new desktop packages; no XFCE/Debian/Kali core changes; no replacement desktop shell; no boot, GRUB, installer, storage, networking, or AI-runtime changes; originals under `Assest/` remain byte-for-byte unchanged.
> **Related records:** `docs/UI_AUDIT.md` (STEP 05.1 audit), `PROGRESS.md` (status), `PROJECT DOCS/04_DESIGN/ASSET_MANIFEST.md` (original assets).

---

## 1. Design Philosophy

KACS OS is **Kali inside, KACS outside**: retain Kali Linux's tools and XFCE foundation while giving the live desktop a recognizable KACS identity.

Implementation principles:

1. **Use the existing component.** XFCE panel, Whisker menu, xfwm4, Thunar, qterminal, xfce4-notifyd, xfce4-screensaver and LightDM are configured or styled; none is replaced.
2. **Overlay, do not overwrite packages.** KACS themes and configs live in the variant `includes.chroot` overlay. Packaged Kali-Dark and Flat-Remix files remain untouched.
3. **Lightweight first.** Existing packages only; no blur compositor, no extra daemon, no continuous animation.
4. **Preserve functionality.** All 22 active panel plugin IDs and all existing useful shortcuts remain. NetworkManager, installer LightDM guards, boot and storage are unchanged.
5. **Preserve authentic application identity.** Third-party and Kali application icons come from installed icon themes; KACS branding is limited to KACS-native/system touchpoints.
6. **Reversible.** Removing the STEP 05 overlay files and reverting the small build/hook/doc edits restores the STEP 04 foundation.

---

## 2. Brand Identity and Asset Policy

| Item | Decision / implementation |
|---|---|
| Primary mark | `Assest/icon.png` (1024×1024, SHA-256 `e8b9144f…d11dbb7`), original preserved |
| Derived mark | `kacs.png` at 16/24/32/48/64/128/256/512 px under `/usr/share/icons/KACS/*/apps/`; unmodified proportions |
| Wallpaper | `Assest/Wallpaper/Default.jpeg` (1344×756, SHA-256 `8c959fd0…83a9363`) applied unmodified from runtime copy `/usr/share/kacs/assets/wallpapers/Default.jpeg` |
| Alternative wallpapers | `Assest/Wallpaper/01.jpeg`–`04.jpeg` remain copied byte-for-byte but not applied |
| Brand name | KACS OS / KACS-Dark / KACS icon theme |
| Greeter identity | LightDM GTK greeter uses KACS wallpaper, `KACS-Dark` theme, `KACS` icon theme, `#kacs` avatar |
| Assets not created | No `mark.png`, no redrawn logo, no new wallpaper artwork |
| Open asset questions | OQ-018 (asset redistribution rights), OQ-019 (banner wording/missing mark), OQ-022 (asset count) remain open; no rights are invented |

Derived asset records live in `/usr/share/doc/kacs-desktop/SOURCES.md` in the overlay.

---

## 3. Design Tokens

### 3.1 Colours

| Token | Hex | Role |
|---|---|---|
| `panel` | `#0C1116` | Primary background, panel/terminal base |
| `raised` | `#162029` | Hover/active surfaces, cards, notification, titlebar |
| `line` | `#1E2A33` | Borders, separators, focus rings |
| `text` | `#F2F6F8` | Primary text on dark surfaces |
| `muted` | `#8FA0AC` | Secondary text, inactive labels/icons |
| `disabled` | `#52616B` | Disabled text |
| `cyan` | `#00CDF7` | Focus, selection, active indicator, link |
| `teal` | `#00CBAE` | Success state |
| `ocean` | `#007F9B` / `#00A7C9` | Restrained accent/hover tones; not body-text background |
| `amber` | `#FFB547` | Pending/attention |
| `red` | `#FF5C6C` | Error/destructive |

Measured WCAG contrast values from the design audit: `#F2F6F8` on `#0C1116` = 17.44:1, `#8FA0AC` on `#0C1116` = 7.04:1, `#00CDF7` on `#0C1116` = 10.00:1. `ocean` is restricted to non-text or large graphic accents.

### 3.2 Surfaces, radii, spacing, motion

- Radii: 4 px rows/search, 8 px buttons/menus/panel tiles, 12 px launcher/notification/dialog surfaces. Panel outer surface is flush to the screen edge; only internal tiles are rounded.
- Spacing scale: 4/8/12/16/24/32/48 px; panel width 48 px; internal panel item margin 2–4 px.
- Elevation: `0 4px 12px rgba(0,0,0,.35)` for cards/menus; `0 8px 24px rgba(0,0,0,.45)` for notifications.
- Panel glass: `rgba(12,17,22,0.90)`, 1 px `#1E2A33` inner border, no blur.
- Launcher glass: `rgba(12,17,22,0.97)`, 12 px radius; solid/opaque fallback when compositing is absent.
- Motion: restrained GTK hover/pressed states only; no continuous animations, pulsing, or expensive effects.

---

## 4. Complete Desktop Layout

- **Screen:** existing XFCE session (`xfdesktop4`, `xfce4-panel`, `xfwm4`, Whisker menu, notifyd, LightDM).
- **Desktop area:** wallpaper `Default.jpeg` with image style 5 (zoom), desktop icons Home/File System/removable/Trash, 48 px.
- **Right edge:** 48 px wide, full-height vertical XFCE panel (`mode=1`) at `p=2;x=0;y=0`, locked, length 100, `length-adjust=false`, icon size 32 px.
- **Window work area:** xfwm4 struts reserve the panel area; maximized windows fill the remaining work area.
- **Panel order:** launcher and pinned applications at the top; workspaces and running-window tasklist in the middle; system controls at the bottom via the preserved expanding separator.
- **Notifications:** top-right of the work area using existing `xfce4-notifyd`, left of the taskbar.
- **Workspaces:** four existing workspaces and existing pager/shortcuts retained.
- **LightDM:** separate full-screen greeter surface before the session starts.

---

## 5. Right-Side Taskbar Specification

Implemented in `etc/xdg/xfce4/panel/default.xml` and `KACS-Dark/gtk-3.0/gtk.css`:

| Property | Value | Reason |
|---|---|---|
| Panel ID | `1` | Existing panel retained |
| Position | `p=2;x=0;y=0` | Top-right corner token for right-edge vertical attachment in XFCE 4.20 |
| Mode | `1` | Vertical panel |
| Rows | `1` | Single column |
| Length | `100`, `length-adjust=false` | Full screen height |
| Size | `48` | Dedicated taskbar width |
| Icon size | `32` | App tiles within 48 px width |
| Position locked | `true` | Prevents accidental drag away from edge |
| Auto-hide | Default off | Taskbar visible by default; optional user setting retained |
| Background | `rgba(12,17,22,0.90)` with 1 px left border | Translucent dark glass-inspired; solid fallback |
| Active indicator | `rgba(22,32,41,0.98)` + `inset 2px 0 0 #00CDF7` | Active/checked panel button indication; tasklist also indicates running windows |
| Hover | `rgba(22,32,41,0.95)` | Hover feedback; existing tooltips retained |

All 22 active plugin IDs (Whisker, separators, show desktop, directory menu, three launchers, pager, tasklist, cpugraph, systray, VPN genmon, pulseaudio, notification, power manager, clock, actions) remain in order. The cpugraph width is compacted from 128 to 40 for the vertical taskbar; clock uses Cantarell 10; VPN genmon uses IBM Plex Mono 8. The malformed baseline comment block was corrected into valid XML while preserving the disabled light-panel reference.

---

## 6. Application Launcher

- Existing **Whisker menu** retained (no new launcher framework).
- `button-icon=kacs` uses the KACS mark; menu dimensions 520×680 (reduced from 570×700 to fit 1280×800).
- Existing search, installed `.desktop` entries, categories, hierarchy, favorites, keyboard navigation (type to search, arrows, Enter, Escape) and settings/logout commands remain enabled.
- `xfce4-popup-whiskermenu` remains available via **Super tap** (existing `xcape` autostart mapping `Super_L=Control_L|Escape` → `<Primary>Escape`) and **Alt+F1**.
- Styling: KACS-Dark overrides for menu window, search field, category pane, selected rows, hover and focus outlines.

---

## 7. Window Management and Workspaces

- **XFWM4 kept**; `general/theme=KACS-Dark`; `use_compositing=true` uses existing XFWM4 compositor for panel/notification alpha.
- KACS-Dark XFWM4 assets are recolored derivatives of Kali-Dark (graphite/ash surfaces `#162029` / `#0C1116`, border `#1E2A33`, cyan control accents) with `themerc` active text `#F2F6F8`, inactive `#8FA0AC`.
- Existing button layout `O|HMC`, title font `Cantarell Bold 9`, `easy_click=Super`, 4 workspaces, tile/cycle/wrap settings preserved.
- GTK windows/menus/dialogs use 8–12 px rounded corners where the toolkit supports them; XFWM4 frame geometry remains the existing theme geometry (no risky frame rewrite).
- Workspace switching remains via existing pager, `<Super>Tab`, Ctrl+Super+numbers/arrows, Alt+Tab/Alt+Shift+Tab.

---

## 8. Lightweight Effects and Liquid Glass Styling

- Implemented with **GTK CSS and XFWM4 compositing only**; no new compositor and no background service.
- Surfaces: translucent panel (90%), launcher (97%), notification card and dialogs with subtle border, soft shadow and restrained hover transitions.
- Styled components: panel, Whisker menu, notifications, application menus/dialogs, GTK3/GTK4 palette, Thunar sidebar/toolbar/views, QTerminal scheme, Qt5/Qt6 palettes, LightDM greeter.
- Blur: **disabled by default**; `picom` not installed. XFWM4 compositing provides transparency/shadows only. If compositing is disabled or unavailable, surfaces fall back to dark solid colours.
- No animations beyond built-in toolkits' short hover/press feedback.

---

## 9. Panel Plugin Inventory and Preservation

All active baseline plugins are preserved in `default.xml` IDs 1–22:

| IDs | Plugins | Placement / change |
|---|---|---|
| 1 | whiskermenu | Top; KACS icon via `defaults.rc` |
| 2 | separator | Preserved |
| 3 | showdesktop | Preserved |
| 4 | directorymenu | Preserved |
| 5–7 | launcher groups (editor, Firefox, terminal/root/PowerShell) | Preserved |
| 8 | separator | Preserved |
| 9 | pager | Preserved |
| 10 | separator | Preserved |
| 11 | tasklist (icon-only, grouped) | Middle; active-window indicator |
| 12 | expanding separator | Pushes system area to bottom |
| 13 | cpugraph | Compacted width 40; colors retained |
| 14 | systray | Preserved; NetworkManager applet remains |
| 15 | genmon VPN IP | Preserved; monospace family updated |
| 16 | pulseaudio | Preserved |
| 17 | notification-plugin | Preserved |
| 18 | power-manager-plugin | Preserved |
| 19 | clock | Preserved; Cantarell 10 |
| 20–21 | separators | Preserved |
| 22 | actions (`+lock-screen`, `+logout` etc.) | Bottom session controls preserved |

Commented alternative light-panel IDs 900/2200 remain documented in the XML comment.

---

## 10. Notifications

- Existing `xfce4-notifyd` retained; no replacement daemon.
- KACS-Dark CSS styles `#XfceNotifyWindow` with `#162029` card, `#1E2A33` border, 12 px radius, soft shadow, `#F2F6F8` summary text, `#D5DEE4` body, hover accent button.
- Notification position remains XFCE default; VM screenshot checks visibility and readability.

---

## 11. Icon System and Icon Policy

- New icon theme `/usr/share/icons/KACS/`:
  - `Inherits=hicolor,Flat-Remix-Blue-Dark`
  - Contains only KACS mark sizes for application/launcher/greeter use.
  - Authentic Kali tool and third-party application icons resolve from inherited `hicolor`/Flat-Remix themes; no app icon is replaced with a KACS icon.
- `xsettings.xml`: `IconThemeName=KACS`; GTK2/3 configs use `KACS` with `hicolor` fallback; Qt5/Qt6 use `KACS`.
- Existing `Flat-Remix-Blue-Dark` (~56 MB) and `hicolor` remain installed; no Papirus (~190.6 MB) installed.
- Icon caches refreshed in the build hook for `KACS` and `hicolor`.
- Licensing/attribution for derived KACS icons and inherited themes recorded in `/usr/share/doc/kacs-desktop/SOURCES.md`, `Kali-Dark.copyright`, `fonts-cantarell.copyright`, `fonts-ibm-plex.copyright`.

---

## 12. Typography

- Interface: **Cantarell** (installed; OFL-1.1), verified available; fallback path if Exo 2 is approved later.
- Monospace: **IBM Plex Mono** (installed; OFL-1.1, verified), replacing Fira Code in XFCE monospace settings, QTerminal, Qt6 fixed font, panel genmon.
- Sizes: XFCE UI 11 pt; WM title Cantarell Bold 9; panel clock Cantarell 10; terminal/monospace 10 pt; Qt6 general Cantarell 11 / fixed IBM Plex Mono 10.
- Existing Xft settings (`hintslight`, hinting 1, RGB, antialias) retained.
- Qt5ct binary font values were left at baseline to avoid corrupting its QSettings-encoded font format; QTerminal (the main Qt terminal) uses `IBM Plex Mono` through `qterminal.ini`.

---

## 13. Wallpaper, Desktop Background, and Lock Screen

- `xfce4-desktop.xml` monitors `monitor0`–`monitor4` set to `/usr/share/kacs/assets/wallpapers/Default.jpeg`, `image-style=5` (zoom), `image-show=true`; desktop icon setup retained.
- Wallpaper is a byte-for-byte runtime copy of `Assest/Wallpaper/Default.jpeg`; original unchanged.
- LightDM greeter background uses the same wallpaper.
- Lock screen uses existing `xfce4-screensaver`/`xflock4` flow with KACS-Dark GTK theming and KACS icon theme applied through session settings; xfce4-screensaver configuration baseline is retained. No new locker, PAM, or greeter package was added. VM lock-screen capture is performed in the desktop harness where the session reaches the lock flow.

---

## 14. LightDM Login Experience

`etc/lightdm/lightdm-gtk-greeter.conf` changes only appearance fields:

- `background = /usr/share/kacs/assets/wallpapers/Default.jpeg`
- `theme-name = KACS-Dark`
- `icon-theme-name = KACS`
- `font-name = Cantarell 11` (retained)
- `default-user-image = #kacs`
- Existing indicators, clock format, screensaver timeout, onboard keyboard setting retained.

Existing installer/display-manager systemd drop-ins (`ConditionKernelCommandLine=!kacs.installer=1`) are untouched. Login/relogin flow is verified by the VM harness.

---

## 15. Keyboard Shortcuts

Existing shortcuts were audited before adding one mapping. Implemented state:

| Shortcut | Action | Source |
|---|---|---|
| Super (tap) | Whisker launcher | Existing `xcape` autostart + `<Primary>Escape`; retained |
| Super+E | File manager (`exo-open --launch FileManager`) | Existing; retained |
| Super+R | Run command (`xfrun4`) | Existing; retained |
| Super+D | Show desktop | Existing XFWM4 `<Super>d = show_desktop_key`; verified present |
| Alt+Tab / Alt+Shift+Tab | Window switching | Existing XFWM4 cycle keys; retained |
| Super+L | Lock screen (`xflock4`) | Existing; retained |
| Super+Shift+S | Region screenshot (`xfce4-screenshooter --region`) | **Added** to commands default; does not conflict with existing `Shift+Print` region or `Super` mappings |
| Super+Tab | Window switching | Existing; retained |
| Print / Shift+Print / Ctrl+Print / Alt+Print / Ctrl+Alt+Print / Ctrl+Shift+Print | Existing screenshot mappings | Retained |
| Alt+F1 / Alt+F2 / Alt+F3 | Launcher / run / appfinder | Retained |

No existing useful shortcut was removed.

---

## 16. Terminal and File Manager

- **QTerminal:** `colorScheme=KACS-Dark`, `fontFamily=IBM Plex Mono`, `fontSize=10`, transparency 0 (solid base; KACS palette dark), tab/split shortcuts preserved; new `/usr/share/qtermwidget6/color-schemes/KACS-Dark.colorscheme` with graphite background and cyan/teal/amber accents.
- **Thunar:** existing file manager; KACS-Dark CSS styles sidebar, toolbar, path bar, selected items and focus; authentic icons from KACS icon theme inheritance; no plugin or configuration removal.
- **Qt:** `/usr/share/qt5ct/colors/KACS-Dark.conf` and `/usr/share/qt6ct/colors/KACS-Dark.conf` set KACS palette; Qt5/Qt6 configs select KACS icon theme and KACS palette; Fusion style/scrollbar QSS retained.
- **GTK:** `KACS-Dark` theme copies Kali-Dark GTK3/GTK4 CSS with KACS palette remap and KACS compositor CSS overrides; original Kali-Dark package remains untouched; GPL-3.0-or-later attribution included.

---

## 17. Performance and Resource Constraints

- No packages added or removed in STEP 05; no new system services; no compositor package (`picom` absent).
- Existing XFWM4 compositing only; transparency uses GPU-friendly alpha without blur; heavy effects disabled.
- Theme footprint is small: derived KACS-Dark ≈1.8 MB, KACS icon PNGs (8 sizes) small relative to installed Flat-Remix/hicolor; no icon package added.
- Launcher is existing Whisker plugin; panel remains XFCE panel.
- Performance baseline beyond prior foundation VM run was not benchmarked in this execution; no speedup is claimed.

---

## 18. Validation, VM Testing, and Evidence

Automated static checks executed:

- `python scripts/validate_repo.py` — 9 checks, 0 failures, 0 warnings (rerun after STEP 05 edits; see final report/PROGRESS).
- XML well-formedness checks for all five modified XFCE XML files.
- Shell syntax checks for `build-kacs.sh` and `zz-kacs-branding.chroot`.
- Generated icon dimension checks (16–512 px) and config grep checks.
- Build hook verifies KACS asset/config presence and parses XML inside the chroot during image build.

VM harness (`scripts/desktop_vm_test.py`) was extended with STEP 05 checks: runtime theme/icon/panel/wallpaper xfconf values, panel window geometry, shortcut runtime properties, icon/theme files, plus existing screenshots and lock-screen capture. Actual ISO build and VM run evidence is recorded in `PROGRESS.md`, `build/output/` and the final STEP 05 report. Claims not backed by executed runs are explicitly marked unverified.

---

## 19. Accessibility and Readability

- Contrast tokens selected to meet WCAG AA for normal text (`#F2F6F8`/`#8FA0AC` on `#0C1116`; `#0C1116` on `#00CDF7`).
- Visible cyan focus outlines added for buttons, entries, spinbuttons, comboboxes, treeviews, iconviews; selected states use cyan background + dark text.
- Status is always paired with text/icon, not colour alone.
- Existing shortcut/keyboard navigation preserved; focus outlines not removed.
- 48 px taskbar width and 32 px icons avoid tiny targets; tooltips retained.
- Reduced-motion: no custom continuous animations exist; no motion-only state communication.

---

## 20. Blur/Compositor Decision and Rollback

- **Decision:** do not install or enable `picom`; blur remains disabled/optional future work. XFWM4 compositing (`use_compositing=true`) is enabled for panel/menu transparency and window/notification shadows because it is built into the existing XFWM4 session and adds no package.
- **Fallback:** if compositing fails, GTK CSS alpha degrades to dark translucent/solid visual; panel remains visible and usable. To force solid surfaces, remove alpha overrides or set XFWM4 compositing false; no configuration depends on blur.
- **Rollback:** remove STEP 05 files from the overlay (`KACS-Dark`, `KACS` icons, STEP 05 configs/docs), revert `xsettings.xml`/`xfwm4.xml`/`xfce4-desktop.xml`/shortcut/panel/whisker/Qt/QTerminal/LightDM overrides to baseline (copy from packaged Kali defaults or prior git state), and revert build/hook/version doc edits. Original `Assest/` files never changed.

---

## 21. Implementation Gate Resolution

| Decision | Resolution |
|---|---|
| Theme | KACS-Dark implemented as overlay derivative of Kali-Dark; packaged theme untouched |
| Icons | KACS icon theme with hicolor first inheritance; authentic app icons preserved; no Papirus |
| Fonts | Cantarell UI + IBM Plex Mono; both already installed and license-verified |
| Wallpaper | `Assest/Wallpaper/Default.jpeg` applied unmodified as authorized by STEP 05 implementation instruction |
| Derived assets | KACS mark sizes and theme derivatives created with source/license records; originals preserved |
| Effects/compositor | Lightweight GTK CSS + XFWM4 compositing; no blur/picom |
| Packages | None added or removed |
| Panel | Existing XFCE panel converted to right-edge full-height vertical; all plugins preserved |
| Launcher | Existing Whisker menu configured/styled; no replacement |
| Shortcuts | Existing mappings preserved; Super+Shift+S added; Super+D/Alt+Tab confirmed present |
| LightDM | Existing greeter configured with KACS wallpaper/theme/icon/avatar; installer guards unchanged |
| Scope boundary | No AI runtime, installer architecture, storage, networking, boot or STEP 06–11 changes |

---

## 22. Asset and Licensing Provenance

- `Assest/` originals: byte-for-byte preserved; build hash check (`asset-hashes-before.txt`/`after.txt`) enforces no mutation.
- KACS-Dark: derived from packaged `Kali-Dark` (`kali-themes-common`, GPL-3.0-or-later); attribution at `/usr/share/themes/KACS-Dark/README.KACS.md` and `/usr/share/doc/kacs-desktop/Kali-Dark.copyright`; `/usr/share/themes/Kali-Dark` untouched.
- KACS icon PNGs: derived from project `Assest/icon.png`; inheritance from installed `Flat-Remix-Blue-Dark`/`hicolor` preserves authentic app icons and package licensing.
- Fonts: no font files copied; installed Cantarell (OFL-1.1) and IBM Plex Mono (OFL-1.1) package copyrights copied to `/usr/share/doc/kacs-desktop/`.
- Wallpaper: project-supplied `Default.jpeg` copied unmodified; rights status OQ-018 remains tracked in open questions.
- Summary record: `/usr/share/doc/kacs-desktop/SOURCES.md`.

---

## 23. Known Limitations and Deferred Items

- **OQ-018 / OQ-019 / OQ-022** asset rights, missing `mark.png`/banner wording, and asset count remain open; this step applies only the user-authorized assets without creating new brand artwork.
- **Blur** is not enabled; no `picom`; only XFWM4 transparency/shadows.
- **XFWM4 frame geometry** remains baseline-size frames recolored; no new rounded window-frame asset rewrite. Rounded corners are applied to GTK widgets/menus/dialogs where toolkit-supported.
- **Exo 2 font** is not installed; Cantarell remains the verified interface font.
- **Papirus** deferred (~190.6 MB); existing icon themes retained.
- **Qt5 font** remains baseline binary setting; IBM Plex Mono is applied to QTerminal and Qt6/QT UI monospace config where safe.
- **Multi-monitor/right-edge strut** behavior needs actual VM confirmation; panel position/sizing is validated in the primary single-display VM run.
- **Performance baseline** beyond VM usability/screenshots not benchmarked; no speed claims.
- **Physical hardware/USB, Secure Boot, installer entry combined re-test** remain outside this STEP 05 execution scope and unverified.

---

## 24. Implementation Evidence and File Map

Overlay files created/modified under `os/live-build/kali-config/variant-kacs/includes.chroot/`:

- `etc/xdg/xfce4/xfconf/xfce-perchannel-xml/{xsettings,xfwm4,xfce4-desktop,xfce4-keyboard-shortcuts}.xml`
- `etc/xdg/xfce4/panel/default.xml`, `etc/xdg/xfce4/whiskermenu/defaults.rc`
- `etc/xdg/gtk-3.0/settings.ini`, `etc/gtk-2.0/gtkrc`
- `etc/xdg/qt5ct/qt5ct.conf`, `etc/xdg/qt6ct/qt6ct.conf`, `etc/xdg/qterminal.org/qterminal.ini`
- `etc/lightdm/lightdm-gtk-greeter.conf`
- `usr/share/themes/KACS-Dark/` (GTK3/GTK4, XFWM4 frames, GTK2 fallback, index, attribution)
- `usr/share/icons/KACS/` (`index.theme` + 8 `kacs.png` sizes)
- `usr/share/qtermwidget6/color-schemes/KACS-Dark.colorscheme`
- `usr/share/qt5ct/colors/KACS-Dark.conf`, `usr/share/qt6ct/colors/KACS-Dark.conf`
- `usr/share/doc/kacs-desktop/{SOURCES.md,Kali-Dark.copyright,fonts-*.copyright}`
- `usr/share/kacs/desktop/` reference copies of baseline theme/Qt/QTerminal files for provenance

Build/integration edits:

- `os/live-build/build-kacs.sh` — STEP 05 version `2026.4-step05-desktop`, input checks, wallpaper/BUILD_INFO scope wording.
- `os/live-build/kali-config/variant-kacs/hooks/live/zz-kacs-branding.chroot` — STEP 05 file/config/XML verification, icon cache refresh, updated `/etc/kacs-release`.
- `scripts/desktop_vm_test.py` — STEP 05 runtime/config diagnostics and lock-screen capture.
- `PROGRESS.md`, `docs/UI_DESIGN_DECISIONS.md` — actual status and decisions.

Verification commands, ISO build outcome, VM screenshots, and any unverified items are reported in the STEP 05 completion report and `PROGRESS.md`.
