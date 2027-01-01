# KACS OS desktop assets — sources and licenses

This directory records the origin and licensing of files added or referenced by
the STEP 05 desktop experience overlay. Original repository assets under
`Assest/` are not overwritten.

## KACS-Dark GTK/XFWM4 theme
- Derived from `Kali-Dark` (`kali-themes-common`, GPL-3.0-or-later).
- Package copyright copied to `Kali-Dark.copyright`.
- KACS palette overrides and attribution are in the theme's `README.KACS.md`.
- Originals under `/usr/share/themes/Kali-Dark` remain untouched.

## KACS icon theme
- `/usr/share/icons/KACS/*/apps/kacs.png` are downsized derivatives of the
  project asset `Assest/icon.png` (original preserved in the repository).
- `Inherits=hicolor,Flat-Remix-Blue-Dark` preserves authentic icons for Kali
  tools and third-party applications from the installed icon themes.
- Flat-Remix icons are distributed by the `kali-themes` package; their package
  copyright and license files remain installed under `/usr/share/doc/kali-themes*`.

## Wallpaper and lock/login background
- `/usr/share/kacs/assets/wallpapers/Default.jpeg` is a runtime copy of
  `Assest/Wallpaper/Default.jpeg` made by `os/live-build/build-kacs.sh`.
- Staged alternatives `Assest/Wallpaper/01.jpeg`–`04.jpeg` are unchanged.

## Typography
- Interface font: Cantarell (OFL-1.1), installed via base packages.
- Monospace font: IBM Plex Mono (OFL-1.1), installed via base packages.
- No font files are copied into this overlay.

## Configuration files
- XFCE, GTK, Qt, QTerminal and LightDM configs are derived from the current
  Kali XFCE live configuration and adapted for KACS. No third-party packages were
  added for STEP 05.
