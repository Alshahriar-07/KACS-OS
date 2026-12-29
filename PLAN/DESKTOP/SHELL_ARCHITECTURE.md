# Desktop Shell Architecture

## Direction
A purpose-built KACS desktop environment with a focused workspace, not a browser-like dashboard.

## Candidate stack
Tauri 2 + React + TypeScript + Vite for shell UI; Rust integration for native system services. Evaluate XFCE as the initial stable desktop foundation and integrate the shell incrementally. A Tauri window alone does not replace a complete desktop environment: panel, window manager, session lifecycle, launcher, display settings, lock screen, notifications, and accessibility need explicit integration.

## Main surfaces
- Desktop and panel
- App launcher
- Research workspace
- Terminal
- Browser
- Package Center
- Storage and network settings
- AI agent activity and approvals
- System settings

## Design constraints
Use existing wallpaper and icon assets. Avoid generic cards, giant typography, excessive borders, random gradients, and decorative graphs without operational value.
