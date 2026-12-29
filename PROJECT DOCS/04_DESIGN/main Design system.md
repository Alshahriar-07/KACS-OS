# KACS OS Design System (v0.1, planned)

Think. Discover. Analyze. Secure.

## Principles
1. Agent activity is always visible. Nothing runs without a scope.
2. Risky actions wait for approval and show the exact command.
3. Black and white for brand and boot; color only carries meaning.
4. Usable on an 8 GB machine: blur only on the taskbar (with a solid fallback), no heavy animation.

## Color
| Token | Hex | Use |
|---|---|---|
| `void` | #000000 | GRUB, boot, deepest background |
| `panel` | #0C1116 | Taskbar, windows |
| `raised` | #162029 | Active app, hover |
| `line` | #1E2A33 | Borders, dividers |
| `text` | #F2F6F8 | Primary text |
| `muted` | #8FA0AC | Secondary text |
| `cyan` | #00CDF7 | Focus, selection, primary button (black text) |
| `teal` | #00CBAE | Success, done |
| `ocean` | #0085A6 | Launcher |
| `amber` | #FFB547 | Waiting for approval |
| `red` | #FF5C6C | Blocked, error, destructive |

Status is never shown by color alone; pair it with a text label.

## Typography
- UI: **Exo 2** 400 / 500 / 600
- Terminal, commands, GRUB: **IBM Plex Mono** 400 / 500
- Scale (px): 12, 14, 16 (body), 18, 24, 32
- For GRUB, convert the font to PF2 with `grub-mkfont`.

## Spacing and shape
- Spacing: 4, 8, 12, 16, 24, 32, 48
- Radius: 4 (menu rows), 8 (buttons), 12 (windows), 9 (app tiles)
- Window shadow: `0 20px 50px rgba(0,0,0,.45)`

## Assets
All original files live under `Assest/` (spelling preserved; ADR-017). See `ASSET_MANIFEST.md` for hashes, dimensions, and validation status.

| File | Use |
|---|---|
| `grub-background.jpeg` | GRUB background |
| `Bootpage.jpeg` | Plymouth splash |
| `Default.jpeg` | Default wallpaper |
| `icon.png`, `icon.ico` | Color app icon (on light surfaces) |

The legacy plan listed a `mark.png` (white mark on dark surfaces); that file does not exist in `Assest/`. The reference is corrected here and tracked in OQ-019. `Assest/icon.png` is the only supplied brand mark; no artwork was generated.

## Components
**Taskbar (right, narrow liquid glass):** 48px wide, full height, flush to the right edge. App icons centered vertically; tray and clock at the bottom.
- Glass: white 5-24% diagonal gradient, `blur(18px) saturate(180%)`, 1px white 28% border, inner top-left highlight
- Icons: 32px gradient tiles, radius 9, white glyph, 8px gap
- Running: 5px `cyan` dot; needs approval: `amber` dot (tooltip states it in text)
- Fallback without blur: solid `panel` at 92% opacity
- Windows maximize to `screen width - 48px`.

**GRUB menu:** 600px wide, centered, 52px rows. Selected row: `cyan` fill, black text. Countdown 8 s.

**Boot splash:** centered mark, 320×4px progress bar (teal to cyan), one plain status line. `Esc` shows the log.

**Window:** `panel` background, 1px `line` border, 48px title bar.

**Approval card:** step list, exact command in mono, `Approve <action>` (primary) and `Deny` (outline). Deny is the default keyboard focus.

**Buttons:** 44px high. Focus: 2px `cyan` outline, 2px offset.

## Motion
120 ms hover, 180 ms panel open, `ease-out`. Respect reduced motion.

## Implementation map (XFCE base)
| Surface | Tool |
|---|---|
| GRUB | GRUB2 `theme.txt` |
| Boot splash | Plymouth script theme |
| Right taskbar | `xfce4-panel` vertical + `picom` blur, or a custom shell dock |
| Widgets | GTK 3 CSS theme |
| Agent panel | Custom KACS shell app |
