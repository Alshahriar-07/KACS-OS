# KACS OS — STEP 05.1 Desktop UI Audit and Design Foundation

> **Audit date:** 2027-01-01
> **Task scope:** STEP 05.1 audit and design only. No source files, packages, ISO, boot, installer, storage, network, AI architecture, or runtime were changed.
> **Mandatory input:** `OS_FRONTEND_UPDATE.md` was absent during the first audit pass. The full text was supplied by the user on 2027-01-01, saved in Markdown at `OS_FRONTEND_UPDATE.md`, read completely, and reconciled against this audit in Appendix A.
> **Evidence method:** direct inspection of repository files, existing build outputs and screenshots, and read-only inspection of the WSL2 `kacs-build` chroot. No VM was started and no check was run that modifies the system.
> **Recommendation:** **GO for STEP 05.2**, bounded to existing XFCE configuration and approved theme/assets, subject to the approval gates in §11. The technical assessment found no architecture blocker for this bounded phase. No implementation was started.

---

## 1. Current Desktop Architecture

KACS OS is currently an unbranded Kali Linux live image with the Kali XFCE foundation. It is not a completed KACS desktop.

```text
os/live-build/build-kacs.sh (WSL2 Kali, pinned kali-live commit adb2e389...)
  -> overlays os/live-build/kali-config/variant-kacs/
  -> package lists: kacs.list.chroot, kacs-desktop.list.chroot,
     hardware-support.list.chroot, kacs-installer.list.chroot
  -> hook zz-kacs-branding.chroot:
       verifies XFCE/LightDM files, enables LightDM and NetworkManager,
       restores Plymouth Theme=kacs, verifies installer files,
       writes /etc/kacs-release, rebuilds initramfs
  -> live-build produces the UEFI/BIOS hybrid ISO
  -> LightDM starts the XFCE session as the live user
```

Confirmed stack in the tested chroot (`/root/kacs/work-xfce/kali-live/chroot`):

| Component | Package / version | Notes |
|---|---|---|
| Desktop meta package | `kali-desktop-xfce 2026.4.4` | From Kali `kali-desktop-xfce` |
| Session | `xfce4-session 4.20.4-1` | Xorg session, not Wayland |
| Window manager | `xfwm4 4.20.0-1` | X11 window manager and optional compositor |
| Panel | `xfce4-panel 4.20.8-1` | 22 configured plugins |
| Desktop manager | `xfdesktop4 4.20.2-2` | Wallpaper and desktop icons |
| Settings | `xfce4-settings 4.20.5-1` | Settings manager and `xfsettingsd` |
| File manager | `thunar 4.20.10-1` | With `thunar-volman`, `tumbler` |
| Launcher | `xfce4-whiskermenu-plugin 2.10.1-1` | Whisker menu |
| Terminal | `qterminal 2.4.0-1` | Qt-based terminal |
| Browser | `firefox-esr 153.8.0esr-2` | Installed via the Kali desktop stack |
| Display manager | `lightdm 1.33.1-5` | Enabled by the KACS hook |
| Greeter | `lightdm-gtk-greeter 2.0.9-5` | Configured by `kali-themes` |
| GTK | `libgtk-3-0t64 3.24.52-3` | GTK3; GTK2 libraries also present |
| Qt configuration | `qt5ct 1.9-2+b1`, `qt6ct 0.11-2+b2` | Qt apps have separate theme settings |
| Themes | `kali-themes 2026.4.4`, `kali-themes-common 2026.4.4` | Provides Kali-Dark/Light and Flat-Remix icons |
| Sudo/key tooling | `xcape 1.2-3+b2`, `xdotool` | Used for Super-key behavior and tests |
| Session/system | `xfce4-notifyd 0.9.7-2`, `xfce4-power-manager 4.20.1-1`, `xfce4-screensaver 4.20.2-1` | Notifications, power, lock |
| Panel plugins | `xfce4-whiskermenu-plugin`, `xfce4-cpugraph-plugin 1.2.10-1+b3`, `xfce4-genmon-plugin 4.3.0-1+b2`, `xfce4-pulseaudio-plugin 0.5.1-1+b1`, `xfce4-power-manager-plugins 4.20.1-1`, `xfce4-clipman-plugin 2:1.6.6-1` | Plus built-in separator, showdesktop, directorymenu, launcher, pager, tasklist, systray, notification, clock and actions |
| Fonts | `fonts-cantarell 0.311-3`, `fonts-firacode 6.2-3`, `fonts-ibm-plex 6.1.1-3`, `fonts-quicksand 0.2016-2.1`, `fonts-dejavu` | Exo 2 is not installed |

The recorded VM run (`build/output/vm-desktop-xfce/`) booted the latest ISO (`2026.4-step04-xfce`) with QEMU/KVM UEFI (OVMF, Secure Boot disabled), `-m 3072 -smp 2 -vga std`. It recorded: serial login OK, XFCE session processes OK, Thunar/qterminal/nm-connection-editor/xfce4-settings launch OK, notification shown, graphical logout and re-login OK, clean QEMU exit `rc=0`. The nine screenshots confirm an unbranded Kali XFCE desktop and Kali LightDM greeter (hostname `kacs`).

The repo overlay currently contains **no** GTK theme, icon theme, panel, window-manager, or greeter customization files. `includes.chroot` contains only `/etc/issue`, live config, Plymouth config, systemd units, X11 wrapper config, installer files, KACS asset copies, Plymouth theme files and `hicolor/1024x1024/apps/kacs.png`. `build-kacs.sh` copies KACS wallpapers to `/usr/share/kacs/assets/wallpapers/` but does not apply them.

---

## 2. Existing Component Inventory

| Area | Existing component / path | State and ownership |
|---|---|---|
| GTK 3 theme | `/etc/xdg/gtk-3.0/settings.ini`; `/usr/share/themes/Kali-Dark/` | `gtk-theme-name=Kali-Dark`; supplied by `kali-themes` |
| GTK 2 theme | `/etc/gtk-2.0/gtkrc`; `/usr/share/themes/Kali-Dark/` | `gtk-theme-name="Kali-Dark"` |
| XFCE theme channel | `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml` | `Net/ThemeName=Kali-Dark`, `Net/IconThemeName=Flat-Remix-Blue-Dark` |
| Icon themes | `/usr/share/icons/` | `Flat-Remix-*` (current), `Adwaita`, `hicolor`, `HighContrast`, `Tango`, `gnome`, `locolor`, `Windows-10-Icons`, `desktop-base` |
| Qt style/icon config | `/etc/xdg/qt5ct/qt5ct.conf`, `/etc/xdg/qt6ct/qt6ct.conf` | `icon_theme=Flat-Remix-Blue-Dark`; color scheme `Kali-Dark`; Fusion style |
| Window manager | `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml` | Theme `Kali-Dark`; button layout `O\|HMC`; `easy_click=Super`; 4 workspaces; no explicit compositor block |
| Panel | `/etc/xdg/xfce4/panel/default.xml` | One top panel, 22 plugins, locked, size 34, length 100 |
| Whisker menu | `/etc/xdg/xfce4/whiskermenu/defaults.rc` | Width 570, height 700, hierarchy on, favorites list, button icon `kali-panel-menu` |
| Desktop | `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml` | Desktop icons enabled (Home, File System, Trash, Floppy Disk), icon size 48; Kali wallpaper for monitors 0–4 |
| Display manager | `/etc/lightdm/lightdm.conf`, `/etc/lightdm/lightdm.conf.d/01_kali.conf` | Defaults; `session-wrapper=/etc/lightdm/Xsession`; LightDM enabled by hook |
| Greeter | `/etc/lightdm/lightdm-gtk-greeter.conf` | `theme-name=Kali-Light`, `icon-theme-name=Flat-Remix-Blue-Light`, Kali login background, default user image `#emblem-kali` |
| Installer display guard | `.../includes.chroot/etc/systemd/system/lightdm.service.d/10-kacs-installer.conf` and `display-manager.service.d/10-kacs-installer.conf` | `ConditionKernelCommandLine=!kacs.installer=1`; must remain untouched |
| Notifications / audio / power / lock | `xfce4-notifyd`, `xfce4-pulseaudio-plugin`, `pipewire-pulse`, `pavucontrol`, `xfce4-power-manager`, `xfce4-screensaver` | Working in the recorded VM; preserve |
| Keyboard shortcuts | `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml`; `/etc/xdg/autostart/xcape-super-key-bind.desktop` | Kali defaults include Super+E/F/T/W/R/L/P/D and Alt+F2/F3; `xcape` maps Super_L release to Control_L\|Escape to open Whisker |
| KACS assets | `Assest/` (10 files), `/usr/share/kacs/assets/` | Originals preserved; icon hash `e8b9144f...` matches manifest; wallpapers copied but not applied; `mark.png` is absent (OQ-019) |
| Existing boot branding | `/usr/share/plymouth/themes/kacs/`, boot/GRUB configs | Plymouth theme `kacs` restored by hook; GRUB with KACS background; out of scope for this audit |
| Icon integration guide | `OS ICON.md` | Present as a separate guide; no `icons/` directory or icon integration exists yet |
| Desktop VM harness | `scripts/desktop_vm_test.py` | Tests session, apps, notification, logout/relogin; not yet theme/panel/icon/performance tests |
| Validator/tests | `scripts/validate_repo.py`, `tests/` | Existing repository checks; must stay passing |

Current panel plugins (IDs 1–22, with 900/2200 present only in commented alternate definitions): 1 `whiskermenu`, 2 separator, 3 `showdesktop`, 4 `directorymenu`, 5 launcher (`xfce-text-editor.desktop`), 6 launcher (`firefox-esr.desktop`), 7 launcher (`xfce4-terminal-emulator.desktop`, `root-terminal.desktop`, `kali-pwsh.desktop`), 8 separator, 9 `pager`, 10 separator, 11 `tasklist`, 12 expanding separator, 13 `cpugraph`, 14 `systray`, 15 `genmon` (Kali VPN IP script, 1000 ms), 16 `pulseaudio`, 17 `notification-plugin`, 18 `power-manager-plugin`, 19 `clock`, 20 separator, 21 separator, 22 `actions` (lock/logout shown; other items disabled).

---

## 3. Current Visual Configuration

Exact values that determine the current look:

| Setting | Current value |
|---|---|
| XFCE GTK theme | `Kali-Dark` (`xsettings.xml` and `settings.ini`) |
| XFCE icon theme | `Flat-Remix-Blue-Dark` (`xsettings.xml`, GTK3, GTK2) |
| GTK fallback icon theme | `breeze-dark` (declared, though `breeze-dark` is not in `/usr/share/icons`) |
| Qt icon theme | `Flat-Remix-Blue-Dark` in both `qt5ct` and `qt6ct` |
| WM theme | `xfwm4` theme `Kali-Dark` |
| Font settings | UI `Cantarell 11`; monospace `Fira Code Medium 10`; WM title `Cantarell Bold 9`; panel clock `Cantarell 11` |
| Xft | Antialias on, hint style `hintslight`, hinting 1, RGBA `rgb` |
| Cursor | `Adwaita`, size 24 |
| Panel | Top edge, 34 px high, 100% length, locked, dark style with 22 plugins |
| Desktop icons | Style 2, 48 px icons, Home + File System + Trash + Floppy Disk visible |
| Wallpaper | `/usr/share/backgrounds/kali-16x9/default` (Kali blue geometric wallpaper with KALI/logo) |
| Greeter | `Kali-Light` theme, `Flat-Remix-Blue-Light` icons, Kali login background, hostname `kacs` visible in the recorded screenshot |
| Terminal | `qterminal`; Qt style; `xfce4-terminal/terminalrc` has transparent background and Kali palette |
| Menu button | Whisker uses `kali-panel-menu` icon |

Screenshot review (existing `build/output/vm-desktop-xfce/`): `01-desktop-panel.png` shows the top Kali panel, Kali dragon launcher icon, Flat-Remix app icons, workspaces 1–4, CPU graph, tray, clock and lock icon over the Kali wallpaper. `02-application-menu.png` shows the dark Whisker menu and Kali favorites. `03-file-manager.png` shows Thunar with dark theme and blue Flat-Remix folder icons. `06-system-settings.png` shows dark settings with colorful Flat-Remix icons. `08-login-screen.png` shows the LightDM greeter with Kali dragon, `KALI` background and hostname `kacs`. No KACS visual configuration is applied to the desktop, panel, icons, wallpaper, window manager or greeter. KACS identity currently appears only in boot/GRUB/Plymouth and staged asset files.

Notable visual gaps against the planned design:
- `main Design system.md` specifies Exo 2; Exo 2 is not installed and `apt-cache search "^fonts-exo"` returned no candidate in the current index. IBM Plex Mono (already installed) is available for monospace; Cantarell/Fira Code/Quicksand are installed alternatives.
- `main Design system.md` specifies a 48 px right-side taskbar and app tile style; the actual panel is a 34 px top panel with Kali/Flat-Remix assets.
- `Assest/mark.png` referenced by legacy design text does not exist; `Assest/icon.png` and `Assest/icon.ico` are the supplied mark assets. Do not invent or overwrite assets without the asset-manifest process.

---

## 4. Existing Functionality Preservation Checklist

These items must continue to work after any STEP 05.2 change. "Style allowed" means visual treatment may change; behavior and package ownership must not.

| Item | Existing evidence / behavior | Preservation requirement | Change boundary |
|---|---|---|---|
| GRUB/Plymouth boot branding | Plymouth `Theme=kacs`; KACS GRUB configs; hook restores Plymouth | Keep boot menu entries and boot visuals unchanged | No boot config edits in STEP 05.2 |
| STEP 03 persistence/storage | `boot/persistence/` docs and harness; storage library not in ISO | Do not change storage, boot or persistence behavior | No edits |
| STEP 04 installer | `kacs-installer.service`, launchers, `lightdm`/`display-manager` drop-ins with `kacs.installer=1` | Installer must still start only for the Install entry; LightDM must still be suppressed there | No edits to units/drop-ins |
| Session startup | `xfce4-session 4.20.4`, `xfsettingsd`, `xfwm4`, `xfce4-panel`, `xfdesktop` running in VM | Login must reach a working XFCE session | XFCE config only |
| Window manager | `xfwm4` move/resize, Alt+Tab, workspaces, maximize, decorations | All window actions and workspace switching must work | Theme and shortcut config only |
| Panel core | 22 plugins listed in §2; panel locked, top edge | Every existing control remains reachable; no plugin deleted without replacement | Panel layout/theme config; validate each plugin |
| Whisker menu | Search, favorites, categories, settings/logout commands, `kali-panel-menu` button | Menu must open and launch apps; favorites must stay valid | Icon/theme/position, not favorites removal |
| Application discovery | Installed `.desktop` entries (99 entries audited in chroot) | Existing Kali applications remain available and launchable | No package removal |
| Desktop icons | Home, File System, Trash, Floppy Disk; xfdesktop style 2, 48 px | Desktop right-click and icons must work; removable devices must appear | Wallpaper/icon theme/layout only |
| Thunar | Launch OK; sidebar places; `thunar-volman`, `tumbler`, GVFS | File browsing, mounts, thumbnails and device actions must work | Icon theme/theme only |
| Settings manager | `xfce4-settings-manager` launches; all settings dialogs visible | Settings dialogs must remain launchable | Theme/icons only |
| Notifications | `xfce4-notifyd`; notification screenshot passed | Notifications must display with correct app icon | Theme/icon only |
| Network | NetworkManager active; `nm-applet` running; `nm-connection-editor` launch OK | Network connection and editor must work | Icon/theme only |
| Audio | `pipewire-pulse`, `pavucontrol`, panel pulseaudio plugin | Volume control and mixer must work | Icon/theme only |
| Power/session | `xfce4-power-manager`, lock screen, logout/reboot actions | Lock, logout, reboot and power controls must work | Icon/theme/shortcut only |
| LightDM login/relogin | Greeter process, graphical logout and re-login passed | Login screen must render, accept password and start XFCE | Greeter theme/icon/background config only |
| Keyboard shortcuts | Kali defaults plus `xcape` Super mapping | Existing shortcuts and Super-key behavior must not regress | Additive shortcut config; test all changes |
| Accessibility | Font scaling, keyboard navigation, high-contrast/HighContrast theme available | Text and controls remain readable and operable by keyboard | Theme must keep contrast/focus states |
| Localization/user dirs | `xdg-user-dirs`; Thunar shows Desktop/Documents/Downloads/Music/Pictures/Public/Templates/Videos | User directories and names must remain valid | No change |
| Core applications | `qterminal`, `firefox-esr`, `mousepad`, `parole`, `ristretto`, `engrampa`, `catfish`, `xfce4-screenshooter` | Applications keep launching and remain visible in the menu | Icons/theme only |
| Qt application styling | `qt5ct`/`qt6ct` use Flat-Remix and Kali-Dark; qterminal is Qt | Qt apps must not be left with broken or mismatched icons/theme | Update Qt config consistently with GTK/icon theme |
| Existing KACS assets | `Assest/` hashes match manifest; original files not changed | Never rename, overwrite or delete originals; derived files require manifest process | Additions only, with approval |
| KACS Autonomous Runtime | `KACS_AR/` documentation only; no runtime source | Must remain untouched | No edits |
| No duplicate utilities | Existing XFCE/Kali components provide launcher, panel, terminal, file manager, network, audio, power, notification, screenshot and settings functions | Do not add duplicate utilities; use and customize existing components only (`OS_FRONTEND_UPDATE.md` §2) | None; configuration/theme only |
| Reproducible packaging | Build uses variant overlay, package lists and hook | Every UI change must be in variant includes/package lists/hook, deterministic and rebuildable (`OS_FRONTEND_UPDATE.md` §8) | No manual post-build changes |
| Build integrity | `scripts/validate_repo.py`, unit tests, hook checks, existing VM tests | Validator and tests must keep passing; build hook must still run | Re-run after any change |
| Display scaling | `Kali-*-xHiDPI` themes exist; XFCE scaling settings available | Desktop remains usable at scaled resolutions | Test 1280×800 and one scaled mode |

---

## 5. Proposed KACS Design System

Source: existing `PROJECT DOCS/04_DESIGN/main Design system.md` (planned v0.1), `PROJECT DOCS/04_DESIGN/DESIGN_SYSTEM.md`, `UI OD.md`, the existing KACS mark, and `OS_FRONTEND_UPDATE.md` §§1, 3, 5. These are proposals for STEP 05.2, not implemented changes.

### 5.1 Tokens

| Token | Value | Intended use |
|---|---|---|
| `void` | `#000000` | GRUB/boot/deepest background |
| `panel` | `#0C1116` | Taskbar and window background |
| `raised` | `#162029` | Active app, hover |
| `line` | `#1E2A33` | Borders and dividers |
| `text` | `#F2F6F8` | Primary text |
| `muted` | `#8FA0AC` | Secondary text |
| `cyan` | `#00CDF7` | Focus, selection, primary action |
| `teal` | `#00CBAE` | Success/done |
| `ocean` | `#0085A6` | Launcher accent |
| `amber` | `#FFB547` | Waiting for approval |
| `red` | `#FF5C6C` | Blocked/error/destructive |

Status must be paired with text, never color alone. The mark's white/navy/cyan/teal/blue palette must be preserved.

### 5.2 Typography, spacing and shape

- UI font target: Exo 2 (400/500/600). `fonts-ibm-plex 6.1.1-3` is already installed for monospace; Exo 2 is not installed and no `fonts-exo*` package candidate was found. Fallback decision (Cantarell or Quicksand) or an approved OFL-licensed Exo 2 source is required before implementation.
- Scale: 12, 14, 16 (body), 18, 24, 32 px. Spacing: 4, 8, 12, 16, 24, 32, 48 px. Radius: 4 menu rows, 8 buttons, 12 windows, 9 app tiles.
- Window shadow target: `0 20px 50px rgba(0,0,0,.45)`; panel blur target: `blur(18px) saturate(180%)`; solid fallback `panel` at 92% opacity. Motion target: 120 ms hover, 180 ms panel open, ease-out, with reduced-motion respect.
- Right taskbar proposal: 48 px wide, full height, right edge; app icons vertically centered, tray/clock at bottom; running indicator 5 px cyan dot; approval indicator amber dot with text tooltip; windows maximize to screen width minus 48 px.
- Components: panel/dock, Whisker-based launcher, window frame/title bar, approval card later, system tray, notifications. KACS agent/approval surfaces are future work and must not be built in STEP 05.2.

Contrast must be readable in light and dark contexts (for example the light LightDM greeter and the dark desktop). Status must never rely on color alone. Advanced refraction or light-bending effects are not promised; blur is a conditional optional experiment only (§6.5).

### 5.3 Asset policy

- Keep `Assest/` originals byte-for-byte. Use `Assest/icon.png` as the brand mark source. Do not create `mark.png` unless approved under OQ-019.
- Derived icon sizes, theme assets and previews are new files with documented source, hash and license; follow the asset-manifest change rule before adding them to shipped builds.
- Do not apply wallpapers until the default wallpaper choice is approved; currently staged wallpapers are not active.
- Do not mix arbitrary third-party icon styles. Use one foundation (Papirus-Dark) plus a small KACS overlay and a licensed fallback for missing Kali entries.
- None of these choices is approved yet: the icon family (including Papirus), Exo 2 source/fallback, default wallpaper, and derived brand assets each need an explicit decision before the affected implementation step (`OS_FRONTEND_UPDATE.md` approval boundary, §11).

---

## 6. Technical Compatibility Assessment

### 6.1 KACS GTK theme

**Safest approach:** Keep the packaged Kali-Dark theme untouched and add a small KACS layer that changes only KACS tokens and the specific widgets needed. The preferred first step is a GTK CSS overlay (system/user `gtk.css` loaded after the base theme) and, only if a full theme is required, a dedicated `KACS` theme directory derived from Kali-Dark with its GPL notice. Set theme names through the existing supported settings:

- XFCE/XSettings: `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml` (`Net/ThemeName`).
- GTK3/GTK2 defaults: `/etc/xdg/gtk-3.0/settings.ini`, `/etc/gtk-2.0/gtkrc`.
- Qt apps: `/etc/xdg/qt5ct/qt5ct.conf` and `/etc/xdg/qt6ct/qt6ct.conf` (qterminal uses Qt; GTK settings alone will not change it).
- LightDM greeter: `/etc/lightdm/lightdm-gtk-greeter.conf` uses `theme-name=Kali-Light`; treat the greeter as a separate surface and test login readability separately.

**Compatibility:** GTK3 3.24.52 and GTK2 are present; XFCE uses GTK3. Do not patch files under `/usr/share/themes/Kali-Dark` or packages owned by `kali-themes`; use includes/hook overrides with backups. GTK CSS cannot provide real background blur or full server-side window rounding.

**Risks:** low-contrast text, broken widget states, unreadable focus rings, mixed Qt/GTK appearance, and more missing states than a CSS overlay can cover. If Kali-Dark assets are copied into a derived theme, retain GPL-3.0+ notices and do not reuse Kali logos/trademarks for KACS branding.

### 6.2 Modern icon system

**Current state:** active theme is Flat-Remix-Blue-Dark; Papirus is not installed. A read-only chroot audit of 99 `.desktop` entries found 84 directly covered by Papirus/Papirus-Dark and 15 needing fallback or aliases. `Flat-Remix-Blue-Dark` supplies 12 of those 15; `kali-backtrack`, `kali-halloween` and `kali-hidpi-mode` were not found in either theme and need a controlled override or a decision that the hidden/mode entries are acceptable to map.

**Safest approach:** Add `papirus-icon-theme` (candidate `20260801-1`, Kali repo) as the Linux system icon foundation, then add a dedicated KACS theme overlay with `Inherits=Papirus-Dark,Flat-Remix-Blue-Dark,hicolor` (order to be validated). Use KACS original icon derivatives for the brand/menu icon and only licensed artwork for missing entries. Set the icon theme in XSettings, GTK3, GTK2, both Qt configs and the LightDM greeter. Rebuild caches with `gtk-update-icon-cache` in the build hook and validate all `.desktop` icon names through `Gtk.IconTheme` in a VM.

**Compatibility and cost:** Papirus package metadata reports a 22 MB download and about 190 MB installed (including Papirus, Papirus-Dark and Papirus-Light). This is a measurable ISO/USB and disk-cost increase and must be measured in the build. Icons are lookup-only; runtime cost is small compared with compositor effects. Flat-Remix supplies 12 missing Kali-specific entries; verify all 15 before shipping and do not leave missing application icons where a licensed alternative exists.

**License limits:** Papirus is GPL-3.0; preserve copyright/source/license notices. Fluent UI System Icons is MIT if a few interface glyphs are used; include the MIT notice. Do not scrape or bundle macOSicons artwork without verified per-asset redistribution permission, and do not assume Icons8 free-plan artwork is redistributable. The existing `OS ICON.md` explicitly requires this restraint. `OS ICON.md` was not implemented by this audit.

### 6.3 Right-side vertical taskbar and launcher

**Safest approach:** Use `xfce4-panel 4.20.8` native vertical panel support and a controlled xfconf overlay of `/etc/xdg/xfce4/panel/default.xml`; do not write a new dock or Tauri panel in STEP 05.2 (`OS_FRONTEND_UPDATE.md` §§4.1 and 8 limit this phase to existing XFCE configuration; future shell/Tauri integration in OQ-006 stays outside this phase). Place the existing 22 plugins in a right-edge panel and keep all controls reachable. The exact `position` token should be confirmed against XFCE 4.20.8 in the VM rather than guessed from memory. A 48 px panel changes the usable work area; verify xfwm4 struts and maximize behavior, especially at 1280×800.

**Compatibility concerns to validate plugin by plugin:** `whiskermenu` (button icon and 570×700 menu at right edge), `directorymenu`, launchers, `pager`, `tasklist`, `cpugraph` (currently 128 px wide), `genmon` (runs the Kali VPN-IP script every 1000 ms), `systray`, `pulseaudio`, `notification-plugin`, `power-manager-plugin`, `clock`, separators and `actions`. Some plugins have fixed horizontal widths and may need compact settings, a secondary row, or an overflow decision. Removing a plugin to make the panel fit is not allowed without a replacement and an explicit user decision. Keep the existing top-panel configuration as a rollback candidate until the right panel passes all checks.

**Launcher:** reuse Whisker Menu. Do not create a new launcher framework or hard-coded application catalogue; Whisker reads installed `.desktop` entries (`OS_FRONTEND_UPDATE.md` §4.2). KACS can brand the existing `kali-panel-menu` button through the KACS icon overlay and style the menu through GTK CSS while preserving search, favorites, categories and commands. The current favorites list includes apps such as Terminal, Root Terminal, File Manager, Text Editor, Web Browser, Kali Linux, Kali Tools, Kali Docs, Kali Bugs, OffSec Training, Exploit Database and VulnHub; do not drop or rename them without validation.

### 6.4 Windows-style shortcuts

**Current behavior:** the existing shortcut file already includes Super+E/F (file manager), Super+T (terminal), Super+W (browser), Super+R (run), Super+L (lock), Super+P (display), Super+D (show desktop), Super+Up/Down/Left/Right (tiling/workspace actions), Alt+F1 (Whisker), Alt+F2 (run), Alt+F3 (app finder), Alt+Tab and Kali screenshot shortcuts. `xcape` maps `Super_L` release to `Control_L|Escape` so a Super tap opens Whisker (mapped to `<Primary>Escape`); `xfwm4` also sets `easy_click=Super`.

**Safest approach:** treat most Windows-style bindings as already present and verify/align them rather than installing a new key daemon. Change shortcuts only through `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml`, keep Kali screenshot/accessibility bindings, and test conflict cases with `xdotool` in the VM. Do not remove or alter `xcape` behavior without a replacement, because Super-tap uses it. If `easy_click=Super` causes conflicts, resolve them by an explicit tested decision, not by blind replacement.

Candidate shortcut check against `OS_FRONTEND_UPDATE.md` §4.3: Super (via `xcape`), Super+E, Super+R, Super+D, Alt+Tab and Super+L match existing audited bindings and need VM verification, not new work. Super+Tab (workspace/window overview) and Super+Shift+S (screenshot selection) were not confirmed in the audited binding list; do not add them unless existing XFCE tools support them without conflict. Existing Kali screenshot shortcuts must stay available. Audit all bindings, identify conflicts, preserve useful ones, document changes, and verify each in a desktop session (spec §4.3 steps 1–5).

### 6.5 Lightweight Liquid Glass and rounded windows

**Liquid Glass:** xfwm4's built-in compositor is the only compositor currently implied by the image; explicitly no `picom`, `xcompmgr` or `compton` package is installed and no `compositor` block is configured in the repo/managed `xfwm4.xml`. GTK3 CSS can change colors, translucency and borders but cannot do real backdrop blur. The lowest-risk implementation is a solid dark `panel` surface plus a subtle translucent/highlight style through supported theme/panel settings, with the documented solid fallback. Real blur requires `picom` (candidate `13-1+b1` in Kali) or another compositor; it conflicts with xfwm4 compositing ownership and could be expensive with the tested `-vga std` VM and on modest hardware. **Recommendation:** do not add `picom` by default in the first STEP 05.2 pass; treat blur as an approved optional experiment after performance measurement, with automatic solid fallback and rollback. Optional effects must have a visible disable path (the XFCE compositor setting) and the desktop must stay usable without compositing or GPU acceleration (`OS_FRONTEND_UPDATE.md` §5).

**Rounded windows:** xfwm4 draws server-side frames; GTK CSS border-radius does not control the window manager frame. The safe path is a small KACS xfwm4 theme/override using the current Kali-Dark structure and rounded frame assets, or accepting the existing frame baseline if assets are not approved. `picom` rounded corners are an alternative only if the compositor experiment is approved. Validate shadows, maximized windows, dialogs, tiling and hit areas; keep Kali-Dark as the rollback theme.

### 6.6 Notifications, quick-access controls, Thunar, terminal, and LightDM

- **Notifications:** `xfce4-notifyd 0.9.7-2` is the existing daemon. Customize appearance through the notifyd/GTK theme and icon theme only; do not add another notification daemon. Validate with `notify-send` and real application notifications.
- **Quick-access controls:** existing panel plugins already cover the system tray (network `nm-applet`, audio, notifications), `pulseaudio`, `power-manager-plugin`, `actions` (lock/logout) and `clock`. Keep all controls reachable in the vertical panel and keep hover/focus feedback. Do not duplicate them with a new control center or status app.
- **Thunar:** style through the GTK theme, icon theme and existing Thunar settings; do not replace the file manager or alter mount/device behavior.
- **Terminal:** appearance depends on the terminal. `qterminal` is Qt and follows `qt5ct`/`qt6ct` style, palette, font and icon settings, not the GTK theme; `xfce4-terminal`/`terminalrc` is GTK. Identify the default terminal and test its appearance separately from GTK apps.
- **LightDM:** the greeter is a separate surface with its own theme, icon theme and background (`lightdm-gtk-greeter.conf`). Branding must not change login behavior, session selection, or the installer display-manager guard.
- GTK and Qt consistency must be checked separately, as required by spec §7. Revert any change that breaks login, panel, window management, shortcuts, or application launch before continuing (spec §10).

### 6.7 Package dependencies and licensing requirements

| Candidate | Status in current chroot | License / attribution requirement | Decision for STEP 05.2 |
|---|---|---|---|
| `papirus-icon-theme 20260801-1` | Not installed; available in Kali repo | GPL-3.0; include copyright, upstream source URL and GPL notice. Package metadata: 22 MB download, ~190 MB installed. | Recommended for icon foundation, subject to ISO-size check and approval. |
| `Flat-Remix-Blue-Dark` | Installed via `kali-themes-common 2026.4.4` | Provided under `kali-themes` GPL-3.0+ terms; Kali trademark note applies to some graphical elements. | Use as licensed fallback for missing Kali entries; do not copy Kali logos into KACS mark. |
| Fluent UI System Icons | Not installed as a package; MIT-licensed upstream SVGs | MIT; keep copyright/license notice if any SVG is imported. | Optional for missing UI glyphs only; no scrape. |
| macOSicons / Icons8 | Not present | Per-icon proprietary/attribution terms; redistribution not established. | Do not import without explicit license verification and approval. |
| `fonts-ibm-plex 6.1.1-3` | Installed | OFL-1.1; preserve font license notice if redistributed. | Keep; no new package needed for monospace. |
| Exo 2 | Not installed; no `fonts-exo*` candidate found | OFL-1.1 upstream; verify source/package before use. | Choose installed fallback or approve an OFL-licensed source; do not bundle blindly. |
| `picom 13-1+b1` (optional) | Not installed; available in Kali repo | Verify upstream/package license and notices before use. | Defer; performance and compositor-ownership experiment only, with approval. |
| Custom KACS theme/icons/CSS | New files, not yet created | Project Apache-2.0 plus notices for any derived Kali-Dark/Papirus/Flat-Remix assets. | Create only after this audit is approved; record sources/hashes. |
| `lightdm-gtk-greeter-settings`, `xfce4-panel-profiles` | Greeter settings desktop entry exists; no new package required for current plan | Respect existing package licenses. | Not needed for initial plan. |

No package was installed, removed or changed during this audit. Package versions above are from the existing chroot and read-only apt-cache queries.

---

## 7. Performance Assessment

No performance benchmark was run during this audit. The statements below are design-level estimates and required measurements, not measured results.

| Change | Expected cost on modest hardware | Risk / mitigation |
|---|---|---|
| GTK/CSS theme or xfwm4 frame theme | Low CPU/RAM; small asset files | Test idle CPU/RSS before/after; avoid large bitmap shadows and heavy animations. |
| Papirus-Dark icon theme | Low runtime cost; package adds ~190 MB installed (22 MB download metadata) and more disk reads/cache | Measure ISO size delta, installed size, VM disk use and icon lookup behavior; consider fallback to current theme if size is unacceptable. |
| Right 48 px panel with existing 22 plugins | Same panel/runtime class; plugin polling unchanged | `genmon` polls every 1000 ms and `cpugraph` redraws; measure idle CPU. Test plugin layout, panel strut, maximize and 1280×800 usability. |
| Whisker launcher | Already used; no new process | Verify menu open time and favorites; no added daemon. |
| Keyboard shortcut additions | Negligible | Verify no duplicate/conflicting bindings; keep existing `xcape` process. |
| Liquid Glass blur (`picom`) if approved | Potentially high on software-rendered VM (`-vga std`, 2 vCPU, 3 GB RAM) and on low-end GPUs | Not enabled by default. Provide solid panel fallback; measure idle/blur CPU/RSS, frame responsiveness and GPU availability; only adopt if target hardware test passes. |
| Rounded window frames via xfwm4 theme | Low (alpha pixmaps/shadows) | Test maximized/dialog/tile rendering and memory; avoid compositor double-buffering issues. |
| Fonts | Small disk/RAM impact if a new OFL font family is added | Prefer installed fonts first; measure startup/font cache only if added. |

Baseline to capture in STEP 05.2 before any change: idle CPU/RSS of XFCE session/panel/xfwm4/xfdesktop, `free -m`, package/ISO size, workload launch times, and the existing `desktop_vm_test.py` results. The current VM uses QEMU/KVM UEFI with `-m 3072 -smp 2 -vga std`; physical GPU/Wi-Fi/audio behavior remains unverified.

---

## 8. Component-Based Implementation Sequence

STEP 05.2 is not started. This sequence follows `OS_FRONTEND_UPDATE.md` §11 and is a planning guide only; it does not authorize implementation. Each step is small, reversible, validated in a VM when it affects the image, and requires the approval gates in §11 before packages or assets are changed.

| Step | Component (spec §11) | Proposed change (future) | Validation requirement | Rollback checkpoint |
|---|---|---|---|---|
| 0 | Resolve specification, open questions, and baseline (spec §11.1) | Record baseline config/screenshots/metrics; record that STEP 05.2 configures existing XFCE and does not replace the shell or panel (OQ-006 boundary); approve icon theme, typography, wallpaper and derived assets; authorize packages before any install | Written decision record; baseline captured; validator clean; no edits to boot/installer/storage/network/AI | No runtime changes yet |
| 1 | KACS colors, typography, spacing, component rules (spec §11.2) | Document tokens and rules; choose Exo 2 fallback or approved OFL source; add a minimal KACS GTK CSS token layer over unchanged Kali-Dark | VM/screenshot check: readable contrast and focus states; session starts; no regression; no package change unless approved | Remove KACS CSS, restore GTK config backups |
| 2 | Consistent icon family (spec §11.3) | If approved, add pinned icon package; add KACS icon overlay for brand/menu icon and unresolved entries; update XSettings, GTK3/GTK2, Qt5ct/Qt6ct and greeter icon themes; build icon cache in hook; add license/source notices | VM: `Gtk.IconTheme` resolves all 99 `.desktop` icons (zero missing or justified); Qt and greeter lookup checked; caches build cleanly; ISO/installed size measured; license review passes | Remove package and overlay, restore previous theme names, rebuild/restore icon cache |
| 3 | XFCE panel layout and launcher (spec §11.4) | Convert existing panel to right-edge vertical layout with the existing 22 plugins; brand the Whisker button/menu through the KACS theme; preserve favorites, categories, search and commands; no new catalogue | VM: right edge, full-height geometry, strut and maximize width; all plugin controls and launcher commands work; 1280×800 usable; screenshots reviewed | Restore backed-up panel and Whisker XML; restart `xfce4-panel`/relogin |
| 4 | Non-conflicting keyboard shortcuts (spec §11.5) | Audit existing bindings; verify candidate table; add only supported conflict-free bindings (Super+Tab and Super+Shift+S need proof); preserve `xcape`, Kali defaults and screenshot keys; document changes | VM shortcut matrix with `xdotool`; no conflicts, stuck modifiers, or lost required shortcuts | Restore keyboard-shortcut XML backup; verify in VM |
| 5 | Window decorations and lightweight compositing evaluation (spec §11.6) | Apply approved KACS xfwm4 frame/rounded treatment if assets are approved; evaluate xfwm4 compositor and, only with approval and measurements, optional blur/compositor; keep effects disableable with solid fallback | VM: move/resize/maximize/tile/dialogs/shadows; idle/blur CPU/RSS and responsiveness; fallback works with compositing off; no refraction promises | Restore `Kali-Dark` xfwm4 theme/config; remove optional compositor config; restore solid surfaces |
| 6 | Notifications and quick-access controls (spec §11.7) | Style `xfce4-notifyd` and existing tray/status/action plugins through theme/icon and plugin config; no duplicate daemons or control center | VM: `notify-send` and app notifications; network/audio/power/notifications/actions reachable; hover/focus feedback; no missing status icons | Restore theme/icon and plugin config backups |
| 7 | Thunar, terminal, GTK, and Qt appearance (spec §11.8) | Complete the KACS GTK theme/CSS layer; update `qt5ct`/`qt6ct` for Qt apps including `qterminal`; style Thunar and terminal; check GTK and Qt separately | VM/screenshots: Thunar, qterminal/terminal, settings, dialogs; light/dark contrast; no broken Qt styling; no package-ownership edits | Restore GTK/Qt/Thunar/terminal config backups and remove the KACS layer |
| 8 | LightDM branding (spec §11.9) | Apply approved KACS greeter background/theme/icons using existing assets; do not change login flow, session selection or the installer guard | VM: greeter renders and is readable; password login, logout/relogin; hostname/branding correct; installer display-manager guard intact | Restore `lightdm-gtk-greeter.conf` backup and verify login |
| 9 | Integrated regression, VM, and performance testing (spec §11.10, §12) | Run existing `desktop_vm_test.py` plus new theme/icon/panel/shortcut/accessibility/performance checks; capture metrics and screenshots; check all acceptance criteria (Appendix B); update docs/PROGRESS; run validator/tests; rehearse rollback | All existing and new checks pass; evidence recorded; no unresolved regression in login, panel, WM, shortcuts, apps, notifications, network, Thunar, terminal, settings or installer guard | Restore the full KACS UI overlay/config snapshot if integration fails |

Do not combine these steps into one change. Do not install packages or rebuild the ISO as part of this audit. The KACS GTK token layer started in step 1 can be expanded in step 7 so panel and window styling use the same tokens.

---

## 9. Risks and Rollback Strategy

| Risk | Likelihood / impact | Mitigation | Rollback |
|---|---|---|---|
| Approval gates open (icon theme, Exo 2 source/fallback, wallpaper/mark assets, package installation) | Confirmed / medium | Present each choice with size, license, compatibility and benefit before the affected step; do not install or derive assets without approval | No changes until approved; revert added files/packages |
| OQ-006 future custom shell/Tauri scope; risk of scope creep into shell or panel replacement | Medium / high | `OS_FRONTEND_UPDATE.md` §§4.1 and 8 scope STEP 05.2 to existing XFCE configuration; record the exclusion and update OQ-006 | Revert to XFCE defaults; no shell installed |
| GTK/CSS theme breaks contrast, dialogs or app readability | Medium / medium | Prefer minimal overlay; test light/dark dialogs, focus states, GTK3 and Qt; retain original Kali-Dark | Remove overlay and restore backed-up config files |
| Icon theme leaves missing or mismatched app icons | Medium / medium | Audit all 99 `.desktop` entries in VM; inherit licensed fallback; KACS overrides for unresolved entries; test cache/lookup | Restore Flat-Remix theme names in GTK/Qt/XSettings/greeter; remove overlay |
| Right vertical panel hides/crops plugins or loses tray/clock/actions | High / high | Convert and validate plugin by plugin; keep all controls reachable; test 1280×800 and maximize struts; keep existing panel fallback | Restore `default.xml` backup and restart panel/relogin |
| Super/xcape shortcut conflict | Medium / medium | Keep existing bindings as baseline; test Super tap, Super+E/F/T/W/R/L, Alt+Tab/F2/F3, screenshot keys; change only with evidence | Restore keyboard-shortcut XML backup; verify in VM |
| Liquid Glass blur hurts performance or conflicts with xfwm4 compositor | Medium / high | Solid fallback first; no `picom` by default; benchmark on target/VM; require approval | Remove/disable optional compositor; restore xfwm4 compositing and solid panel |
| Rounded window theme breaks shadows/tiling/dialogs | Medium / medium | Use derived xfwm4 theme with limited scope; test maximize, tile, dialogs, shadow and hit areas | Restore `Kali-Dark` WM theme and previous xfwm4 config |
| Papirus package size/licensing problem | Medium / medium | Measure ISO/installed size; pin version; include GPL notices; review before build; consider narrower licensed subset only with approval | Remove package and restore previous icon theme |
| LightDM greeter unreadable or login/relogin regression | Low / high | Treat greeter config separately; test password login and logout; keep Kali-Light until KACS greeter styling passes | Restore `lightdm-gtk-greeter.conf` backup and verify login |
| Asset/license violation or overwrite of originals | Medium / high | Preserve `Assest/` hashes; do not scrape macOSicons/Icons8; document sources; update asset manifest for derivatives only after approval | Revert added files; originals unchanged; check hashes |
| Regression in boot/installer/storage/network/AI | Low / high | No edits to those components; re-run existing tests and VM checks; verify installer LightDM guard remains intact | Revert UI-only overlay/config commits |
| Documentation/progress drift | Medium / low | Update only accurate sections; note unverified claims and approval gates; re-run validator | Restore documentation from git if needed |

Rollback principle: every config file that will be changed must have a recorded baseline copy and a restore command before the first change. Prefer additive includes/kconf overrides over patching packaged files. No irreversible package removal, package-source change or desktop replacement is allowed.

---

## 10. Testing Plan

No tests were executed for this audit beyond read-only inspection. A passing repository validator does not prove desktop runtime behavior (`OS_FRONTEND_UPDATE.md` §9). STEP 05.2 must execute and record the following:

1. **Static validation before build:** XML well-formedness for xfsettings/xfwm4/xfce4-desktop/panel/keyboard configs; `index.theme` required keys and directory existence; icon cache generation returns success; no broken icon names; license/source file completeness; asset hashes unchanged for `Assest/`; validator and existing unit tests pass.
2. **Icon coverage in the actual KACS environment:** test all `.desktop` entries with `Gtk.IconTheme` under the XFCE session; record missing icons as zero or justified; verify Qt/qterminal and LightDM greeter icon lookup separately; verify panel, Whisker, Thunar, desktop icons, notifications and mounted USB/storage device icons.
3. **Desktop regression harness:** run `scripts/desktop_vm_test.py` on the new ISO and require all existing results: serial login, XFCE session processes, Thunar, qterminal, nm-connection-editor, xfce4-settings-manager, notification, graphical login screen, graphical re-login, clean shutdown `rc=0`. Add checks/screenshots for theme name, icon theme name, panel edge/size, and key apps.
4. **Panel and launcher tests:** verify right-edge placement, full-height geometry, panel strut and maximize width (`screen width - 48`), every plugin control, Whisker search/favorites/categories/login commands, launcher app startup, tray icons, clock, quick-access controls (network, audio, power, notifications, actions), and behavior at 1280×800 (the recorded VM size). Keep old top-panel behavior in rollback.
5. **Window manager/compositor tests:** move, resize, maximize, restore, tile, Alt+Tab, workspaces, dialogs, shadows and rounded corners; confirm no compositor conflict and that solid fallback works if blur is disabled. Measure effect on responsiveness.
6. **Keyboard/accessibility tests:** verify Super-tap, Super+E/F/T/W/R/L/P/D, Alt+F1/F2/F3, Alt+Tab, screenshot combinations, focus visibility, text contrast, font scaling and keyboard-only navigation of Whisker/settings. Confirm `xcape` behavior and no stuck modifier keys.
7. **Performance comparison:** capture idle CPU/RSS and memory before/after, ISO/installed size, icon lookup/startup time, and (only if approved) blur cost on the QEMU/KVM VM. Do not claim a speedup or acceptable overhead without measurements.
8. **Greeter/login tests:** check LightDM greeter rendering, password login, logout/relogin, hostname/branding, and confirm the KACS installer `kacs.installer=1` display-manager guard is unaffected.
9. **Rollback rehearsal:** restore the baseline theme/icon/panel/shortcut files in the VM, confirm the original Kali XFCE look and processes return, then record the rollback evidence.
10. **Manual screenshot review:** screenshots are required for desktop/panel, Whisker menu, Thunar, settings, notifications, login screen and relogin desktop; visual quality must be reviewed by a person, not inferred from process checks.
11. **Acceptance-criteria review:** verify each item in `OS_FRONTEND_UPDATE.md` §12 against recorded evidence using Appendix B; record pass/fail and any approved exception.

Test scope limits: no physical hardware, GPU, Wi-Fi, audio, VMware, Secure Boot, legacy BIOS or real dual-boot validation is available in this host environment. Those remain documented gaps. The available QEMU VM uses software VGA (`-vga std`) and is not representative modest hardware; any decision to enable effects by default requires measurements on representative hardware, which is not available here.

---

## 11. Recommendation for STEP 05.2

**GO for STEP 05.2 — bounded to the existing XFCE desktop and this specification.**

Basis:

1. The mandatory specification is now supplied, read in full, and reconciled in Appendix A.
2. The specification resolves the STEP 05.2 scope part of OQ-006: keep XFCE, keep Xorg, keep LightDM, use existing panel/launcher capabilities, and do not introduce a new desktop shell (§§4.1, 8). The future Tauri/custom-shell question in OQ-006 stays open but is outside STEP 05.2; OQ-006 should be updated to record this boundary.
3. The technical audit found no architecture blocker for a bounded, reversible XFCE visual foundation. Kali/XFCE components already provide the required functions, so no duplicate utilities or shell are needed.

Approval gates before the affected step (the specification's approval boundary withholds blanket authorization):

- **Packages:** explicit approval is required before installing any package, including the recommended `papirus-icon-theme` candidate (GPL-3.0; 22 MB download / ~190 MB installed metadata) and optional `picom` (deferred). Document size, dependencies, license, compatibility and benefit first.
- **Icons:** Papirus or any icon theme is not approved by the specification; choose one coherent family and a licensed fallback for the unresolved entries.
- **Typography:** Exo 2 is absent and has no package candidate; approve an installed fallback (Cantarell or Quicksand) or an OFL-licensed source.
- **Branding assets:** approve the default wallpaper and any derived KACS assets; do not create or overwrite `Assest/` files or `mark.png` (OQ-019) without the asset-manifest process.
- **Effects:** no compositor/blur change without compatibility and performance evidence, a disable path and a solid fallback.
- **Runtime testing:** a VM boot test of the resulting ISO is required for each image-affecting change; this audit did not run one.

No implementation was started by this audit. A GO to start STEP 05.2 does not authorize skipping these gates.

---

## Audit Evidence and Limitations

Inspected sources:

- Repository: `OS_FRONTEND_UPDATE.md`, `OS ICON.md`, `UI OD.md`, `PROJECT DOCS/04_DESIGN/DESIGN_SYSTEM.md`, `PROJECT DOCS/04_DESIGN/main Design system.md`, `PROJECT DOCS/04_DESIGN/ASSET_MANIFEST.md`, `PROJECT DOCS/01_ARCHITECTURE/DESKTOP_ARCHITECTURE.md`, `PROJECT DOCS/03_DESKTOP/*.md`, `PROJECT DOCS/17_PROJECT_TRACKING/*`, `OPEN_QUESTIONS.md`, `PROGRESS.md`, `os/live-build/build-kacs.sh`, package lists, hook, includes, systemd drop-ins, boot/desktop docs.
- Existing build artifacts: `build/output/vm-desktop-xfce/` results/summary/system-info/qemu command and screenshots 01, 02, 03, 06, 07, 08 reviewed.
- Read-only WSL2 chroot: `/etc/xdg` XFCE/Gtk/Qt configs, `/etc/lightdm`, theme/icon directories, package versions, `apt-cache` candidate and read-only desktop-entry inventory; no package installation or system modification.

Limitations:

1. `OS_FRONTEND_UPDATE.md` was absent during the first audit pass. The user supplied the full text on 2027-01-01; it was formatted from the pasted text into Markdown (wording preserved) and saved at the repository root, then reconciled here. The original source file was not available to verify character-exact formatting.
2. No VM was booted and no ISO was rebuilt. Desktop behavior claims come from existing recorded results/screenshots, not a fresh run.
3. No performance measurement was taken; performance statements are estimates and test requirements.
4. Qt appearance (including qterminal), LightDM greeter behavior after theme changes, panel plugins in vertical orientation, blur/compositor behavior and rounded frame behavior were assessed from configuration only, not executed. The candidate Super+Tab and Super+Shift+S shortcuts were not confirmed against the audited bindings.
5. Snapshots of the chroot reflect the current WSL worktree state; they may not exactly match every file inside the final ISO. Existing audit limitations in `PROGRESS.md` still apply.
6. No source files, packages or ISO were modified. This task created `docs/UI_AUDIT.md` and saved the supplied `OS_FRONTEND_UPDATE.md`, and made a minimal progress note only.

---

## Appendix A. Specification Reconciliation (`OS_FRONTEND_UPDATE.md`)

| Spec section | Requirement / decision | Where addressed | Decision still required |
|---|---|---|---|
| §1 Product direction | Kali inside, KACS outside; appearance update only; no copying Kali, Windows or Apple branding | §1, §5 | Choose approved KACS branding assets |
| §2 Preservation rules | Keep Kali tools, XFCE, terminal, NetworkManager, file management, settings, LightDM, boot/installer, KACS services and shortcuts; no duplicate utilities | §2, §4 | No |
| §3 Visual identity | Logo, palette, typography, spacing, radii, icons, wallpapers, login; `Assest/` source of truth; no rename or overwrite | §3, §5 | Exo 2 fallback/source; wallpaper; OQ-019 |
| §4.1 Panel | Right-side vertical panel with launcher, pinned/running indicators, tray, workspaces, active window, hover/focus; use XFCE panel | §6.3, §8 step 3 | None for scope; validate plugin layout in VM |
| §4.2 Launcher | KACS-branded, searchable, categorized, keyboard navigation, existing entries, no duplicate catalogue; Whisker allowed | §6.3, §8 step 3 | None |
| §4.3 Shortcuts | Candidate mappings; audit bindings, conflicts, preserve useful ones, document changes, verify in a session | §6.4, §8 step 4 | Confirm Super+Tab and Super+Shift+S support |
| §5 Liquid Glass | Restrained translucency/blur/shadows/radii/animation/contrast; no promise of refraction; disable path; performance measurement; document dependency size/license/etc. | §5, §6.5, §6.7, §7, §10 | Approve/deny optional compositing after evidence |
| §6 Icons | One coherent family; evaluate candidates; Papirus not assumed approved; no mixing; preserve launchers; reversible | §6.2, §8 step 2 | Approve icon family and fallback |
| §7 Components | Customize panel, Whisker, xfwm4, GTK, qt5ct/qt6ct, Thunar, terminal, LightDM; GTK/Qt checked separately | §2, §6.1, §6.6, §8 | None |
| §8 Constraints | XFCE, Xorg, LightDM, no new compositor without evidence, no boot/installer/storage/network/package/AI changes, small isolated changes, reproducible live-build packaging | §1, §4, §6, §8 | None |
| §9 Workflow | Inspect, baseline, define files/packages, implement approved change, validate, VM boot-test, manual verify, logs/resources, document results/limits/rollback; no unperformed claims | §8, §10, Limitations | None |
| §10 Rollback | Keep originals, preserve assets, no destructive replacement, revert on regression, effects disableable, no continuing past unresolved regression | §9, §10 | None |
| §11 Work sequence | 10-step guide; not an authorization | §8 (aligned 1:1) | Approvals per §11 |
| §12 Acceptance criteria | Branding, panel/launcher, shortcuts, icons, GTK/Qt, effects, login/logout/lock/network/files/terminal/settings/apps, Kali package workflows, no architecture/boot change, documented tests, rollback | §10, §11, Appendix B | Verify in STEP 05.2 |
| Approval boundary | No blanket authorization for packages, compositor replacement, architecture changes, or implementation beyond STEP 05 | §11 gates | Explicit user approval per item |

## Appendix B. Acceptance Criteria Verification Checklist (for STEP 05.2)

No item below has been verified in STEP 05.1. Each needs recorded evidence in STEP 05.2.

| # | `OS_FRONTEND_UPDATE.md` §12 criterion | Required evidence | Status |
|---|---|---|---|
| 1 | KACS branding consistent on approved surfaces | Desktop, panel, launcher, greeter screenshots; asset hashes unchanged | Not started |
| 2 | Right-side panel and launcher work reliably | VM geometry/strut/plugin tests; Whisker launch/search tests | Not started |
| 3 | New shortcuts work; existing required shortcuts remain | `xdotool` shortcut matrix in VM; documented binding changes | Not started |
| 4 | Icons consistent and properly licensed | All `.desktop` icon lookup results; license/source files; package license review | Not started |
| 5 | GTK and Qt apps have considered consistent appearance | Thunar, settings, qterminal/Qt app and GTK app screenshots; separate checks | Not started |
| 6 | Optional effects usable on modest hardware | Idle/effect CPU/RSS and responsiveness on representative hardware; disable test | Not started |
| 7 | Login, logout, lock, network, files, terminal, settings, app launch work | `desktop_vm_test.py` results + new interaction checks + screenshots | Not started |
| 8 | Kali tools and package management intact | APT/dpkg smoke check in VM; no package removals; tool launch checks | Not started |
| 9 | No unrelated architecture or boot change | Diff review limited to UI overlay; boot/installer/storage/network/AI files unchanged | Not started |
| 10 | Tests and runtime checks documented | Updated VM results, screenshots, logs, docs/PROGRESS | Not started |
| 11 | Rollback path for each significant customization | Recorded baseline copies, restore commands, rollback rehearsal result | Not started |
