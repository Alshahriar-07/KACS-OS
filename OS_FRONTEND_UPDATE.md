# KACS OS — Frontend & Desktop UI Update Specification

**Document purpose:** Define the visual and interaction-layer update for the existing KACS OS desktop.

**Scope:** Bounded customization of the existing Kali Linux XFCE desktop foundation.

**Priority:** Preserve all existing Kali and KACS functionality. Visual changes must not compromise system behavior.

## 1. Product Direction

KACS OS: Kali inside, KACS outside.

KACS OS remains based on Kali Linux. This work is an appearance and desktop-experience update, not a replacement operating system, desktop architecture rewrite, or redesign of Kali's underlying functionality.

The desired experience combines:

- Kali Linux's existing tools, packages, services, and workflows.
- The usability and shortcut familiarity associated with Windows.
- The refined visual language of modern macOS.
- A restrained KACS visual identity and lightweight Liquid Glass-inspired surfaces.

All branding, assets, themes, icons, and desktop elements must use KACS identity rather than copying Kali, Windows, or Apple branding.

## 2. Non-Negotiable Preservation Rules

The following must remain functional and must not be removed or silently replaced:

- Kali tools, repositories, APT, dpkg, and package-management behavior.
- Existing XFCE session and core desktop components.
- Terminal functionality and shell configuration.
- NetworkManager and network connectivity.
- File management and mounted-volume behavior.
- Existing system settings and administrative utilities.
- LightDM login flow and user-session behavior.
- Existing boot, GRUB, live-boot, persistence, and installer behavior.
- Existing KACS services, runtime, and system architecture.
- Existing keyboard shortcuts unless an approved, documented conflict resolution is applied.

Do not introduce duplicate utilities where an existing Kali/XFCE component already provides the required function.

## 3. Visual Identity

Create a coherent KACS design system covering:

- KACS logo and approved brand assets.
- A restrained KACS color palette.
- Typography and readable text hierarchy.
- Consistent spacing, sizing, and corner radii.
- Application, folder, file-type, status, and system icons.
- Wallpapers and login-screen branding.

Use the existing repository assets as the source of truth. Preserve original files under the existing `Assest/` directory. Do not rename or overwrite source assets as part of theme integration.

## 4. Desktop Experience

### 4.1 Panel and Taskbar

Target a right-side vertical taskbar/panel as the default desktop layout.

Expected behavior:

- Application launcher access.
- Pinned and running application indicators.
- System tray and status access.
- Workspace controls.
- Clear active-window indication.
- Sensible hover and focus feedback.

Use existing XFCE panel capabilities where practical. Do not introduce a new desktop shell solely to achieve this layout.

### 4.2 Application Launcher

Provide a KACS-branded launcher with:

- Searchable installed applications.
- Clear categories and readable labels.
- Keyboard navigation.
- Existing application desktop entries preserved.
- No hard-coded or duplicated application catalogue.

Whisker Menu may be retained and visually customized if it meets these requirements.

### 4.3 Keyboard Shortcuts

Provide familiar shortcuts where they do not conflict with existing system or application bindings. Candidate mappings:

| Shortcut | Intended action |
|---|---|
| Super | Open application launcher |
| Super + E | Open file manager |
| Super + R | Open run-command dialog |
| Super + D | Show desktop |
| Alt + Tab | Switch windows |
| Super + Tab | Workspace/window overview, if supported |
| Super + L | Lock session |
| Super + Shift + S | Screenshot selection, if supported |

Before applying any mapping:

1. Audit existing XFCE, window-manager, application, and xcape bindings.
2. Identify conflicts.
3. Preserve useful existing shortcuts.
4. Document changed bindings.
5. Verify each shortcut in a real desktop session.

Do not assume that every candidate action is available by default. Use existing tools or supported XFCE components.

## 5. Lightweight Liquid Glass-Inspired Appearance

The visual treatment should be restrained and usable, not a heavy effects showcase.

Desired characteristics:

- Subtle translucent surfaces.
- Background blur where supported and affordable.
- Restrained highlights and edge definition.
- Soft shadows and visual depth.
- Consistent rounded corners where supported.
- Limited, purposeful animation.
- Readable contrast in light and dark contexts.

Advanced refraction or light-bending effects are optional and must not be promised unless the selected compositor and rendering stack can support them reliably.

Performance requirements:

- Avoid continuous high-cost effects.
- Avoid unnecessary background services.
- Provide a way to disable optional effects.
- Ensure the desktop remains usable when compositing or GPU acceleration is unavailable.
- Measure resource use on representative modest hardware before enabling effects by default.

Do not install a compositor or large theme/icon dependency without documenting its installed size, dependencies, license, compatibility, and measurable benefit.

## 6. Icons and Applications

Use one coherent icon family across:

- Application launcher and taskbar.
- File manager and folders.
- System settings and utilities.
- File types and mounted devices.
- Notifications and status indicators.

Evaluate candidate icon themes for visual quality, completeness, licensing, package size, maintenance, and compatibility. Do not assume Papirus or any other theme is approved. Avoid mixing unrelated icon styles.

Keep application functionality and desktop-entry metadata intact. Icon changes must be reversible and must not remove application launchers.

## 7. Existing Desktop Components

Customize existing components where practical:

- XFCE panel and plugins.
- Whisker Menu or another compatible launcher.
- XFWM4 window decorations and behavior.
- GTK theme and controls.
- Qt application appearance through the existing qt5ct and qt6ct configuration.
- Thunar appearance.
- Terminal appearance.
- LightDM greeter appearance.

GTK and Qt consistency must be evaluated separately. Do not assume a GTK theme automatically applies to Qt applications.

## 8. Technical Constraints

- Keep XFCE as the desktop foundation for this phase.
- Keep the existing Xorg session unless a separately approved architecture decision changes it.
- Do not replace the display manager.
- Do not introduce a new compositor without compatibility and performance evidence.
- Do not change boot, installer, storage, networking, package-management, or AI-runtime architecture as part of visual work.
- Do not add large dependencies without explicit justification.
- Prefer configuration, theme assets, and small isolated integration changes over system-level modifications.
- Ensure changes are packaged reproducibly through the existing KACS live-build configuration and hooks.

## 9. Implementation and Validation Workflow

For each bounded UI change:

1. Inspect the current implementation and its dependencies.
2. Record the baseline behavior and configuration.
3. Define the exact files and packages affected.
4. Implement only the approved visual/interaction change.
5. Run repository validation and relevant automated checks.
6. Boot-test the resulting desktop in a VM when the change affects the image.
7. Verify the affected interaction manually.
8. Check logs and resource usage where relevant.
9. Record results, limitations, and rollback steps in project documentation.

A successful repository validation alone does not prove desktop runtime behavior. Do not claim VM, hardware, or performance verification unless it was actually performed.

## 10. Rollback and Failure Handling

- Keep original configuration files or provide a clear reversible patch.
- Preserve original KACS assets.
- Avoid destructive replacement of system defaults.
- If a visual change breaks login, panel, window management, shortcuts, or application launch, revert that change before proceeding.
- Keep optional effects disableable.
- Do not continue to later UI work while a regression remains unresolved.

## 11. Suggested UI Work Sequence

This sequence is a planning guide and does not authorize implementation by itself:

1. Resolve the UI specification and relevant open questions.
2. Establish KACS colors, typography, spacing, and component rules.
3. Select and integrate a consistent icon family.
4. Customize XFCE panel layout and launcher.
5. Add non-conflicting keyboard shortcuts.
6. Customize window decorations and evaluate lightweight compositing.
7. Customize notifications and quick-access controls using compatible components.
8. Apply consistent Thunar, terminal, GTK, and Qt appearance.
9. Apply LightDM branding without changing login behavior.
10. Perform integrated regression, VM, and performance testing.

## 12. Acceptance Criteria

The UI update is acceptable only when:

- KACS branding is consistent across the approved desktop surfaces.
- The right-side panel and launcher work reliably.
- New shortcuts work and existing required shortcuts remain available.
- Icons are visually consistent and properly licensed.
- GTK and Qt applications have a considered, consistent appearance.
- Optional visual effects do not make the desktop unusable on modest hardware.
- Login, logout, locking, networking, file management, terminal, system settings, and application launching continue to work.
- Kali tools and package-management workflows remain intact.
- No unrelated system architecture or boot behavior has changed.
- Relevant tests and actual runtime checks are documented.
- A rollback path exists for each significant customization.

**Approval boundary:** This document defines the intended frontend direction. It does not independently authorize package installation, compositor replacement, system architecture changes, or implementation beyond the approved STEP 05 scope.
