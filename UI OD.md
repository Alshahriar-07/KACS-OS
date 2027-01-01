# KACS OS --- UI & Desktop Reformation (UI OD)

**Document:** `UI OD.md`\
**Project:** KACS OS\
**Direction:** Kali Linux Desktop Foundation + KACS Identity + KACS
Technology\
**Status:** Design and implementation guideline

------------------------------------------------------------------------

## 1. Core Decision

KACS OS will **not build a new desktop UI from scratch**.

Instead, it will use the existing Kali Linux desktop experience as its
foundation, preserve its proven desktop workflows, rebrand the visual
identity with KACS assets, and integrate KACS technologies as native
parts of the operating system experience.

> **Kali's mature desktop experience. KACS identity. KACS technology.**

The goal is to deliver the familiarity, responsiveness, stability, and
usability of Kali while making the system recognizably KACS.

## 2. Non-Negotiable Principles

1.  **Preserve before changing.** Inspect the existing desktop
    environment and configuration before modifying anything.
2.  **No unnecessary rebuild.** Do not replace the desktop environment
    or recreate existing desktop components.
3.  **No blind refactoring.** Understand dependencies, current behavior,
    and impact before editing.
4.  **No visual replacement without reason.** Keep working layouts and
    interactions unless a clearly defined KACS requirement needs a
    change.
5.  **Use project assets.** Reuse the existing KACS asset collection; do
    not create generic substitute branding when an appropriate asset
    already exists.
6.  **Incremental changes only.** Make small, isolated, reversible
    changes and validate each one.
7.  **Protect Kali functionality.** Do not break package management,
    desktop services, login, networking, updates, or existing tools.
8.  **Keep user control.** AI and automation must not silently perform
    destructive system-level actions.

## 3. Desktop Foundation

### 3.1 Existing Kali Desktop

Use the desktop environment already installed in the target Kali system.

Do not assume that every installation uses XFCE. First identify the
active desktop environment, display manager, window manager, panel,
compositor, theme system, and relevant configuration paths.

Preserve the existing working components, including where present:

-   Window manager and window behavior
-   Desktop and workspace management
-   Panel, taskbar, system tray, and application launcher
-   Application menu and application discovery
-   File manager and desktop integration
-   System settings
-   Notifications and sound controls
-   Network, power, and session controls
-   Keyboard shortcuts and accessibility behavior
-   Existing animations, transitions, and interaction patterns

### 3.2 Foundation Rule

Kali's existing desktop is the foundation, not a visual reference to
imitate.

Prefer supported themes, icons, configuration, plugins, and desktop
extension points. Avoid patching core desktop packages or replacing
system components when a supported customization mechanism exists.

## 4. KACS Rebranding

Apply KACS identity consistently while retaining the desktop's existing
functionality.

  -----------------------------------------------------------------------
  Area                                KACS treatment
  ----------------------------------- -----------------------------------
  Boot screen                         KACS boot branding using the
                                      existing boot assets

  GRUB                                KACS GRUB background/theme where
                                      safely supported

  Login screen                        KACS identity while preserving
                                      login/session options

  Desktop                             KACS default wallpaper and desktop
                                      presentation

  Icons                               Existing KACS icon assets and a
                                      consistent icon theme

  Panel                               KACS styling and branding without
                                      losing panel functionality

  Application menu                    KACS identity while retaining
                                      installed application entries

  Terminal                            KACS terminal appearance and
                                      identity without changing shell
                                      behavior

  System identity                     KACS OS name and branding in
                                      appropriate user-facing locations

  About/system information            Accurate KACS identity and
                                      underlying system information
  -----------------------------------------------------------------------

### 4.1 Existing Asset Collection

Use the repository's existing asset directory. The current project
directory is named **`Assest/`** (spelling and capitalization are intentional).

Known assets include:

-   `Assest/Boot/Bootpage.jpeg`
-   `Assest/Boot/grub-background.jpeg`
-   `Assest/Wallpaper/01.jpeg` through `04.jpeg`
-   `Assest/Wallpaper/Default.jpeg`
-   `Assest/banner.jpeg`
-   `Assest/icon.png`

Before using an asset, inspect its dimensions, transparency, intended
purpose, and current repository version. Do not rename, move, overwrite,
or duplicate existing assets without checking references and documenting
the change.

If an asset is missing or unsuitable, report that explicitly rather than
silently inventing a replacement.

## 5. KACS Technology Integration

KACS technology should integrate into the existing desktop as system
capabilities and applications. It must not require rebuilding the
desktop shell.

Planned KACS capabilities include:

-   **KACS Autonomous Runtime** --- the existing runtime foundation;
    preserve and extend it rather than rebuilding it.
-   **KACS AI Engine** --- model/provider coordination and AI services.
-   **KACS Chat CLI** --- a visible interface for AI interaction and
    activity.
-   **RAG Knowledge System** --- indexed system/project knowledge with
    clear data boundaries.
-   **System Intelligence** --- system status, diagnostics, and
    explainable recommendations.
-   **Bug Bounty Workflow** --- scoped security research workflows and
    related project management.
-   **USB & Storage System** --- storage discovery, status, and
    user-controlled operations.
-   **AI System Monitoring** --- observable events, health, and resource
    status.

These are KACS capabilities, not reasons to replace Kali's existing
desktop applications. Integrate them through suitable launchers,
services, panels, notifications, or dedicated KACS applications where
appropriate.

### 5.1 Integration Requirements

-   Reuse the existing KACS Autonomous Runtime and established
    architecture.
-   Inspect current services, APIs, processes, and configuration before
    integration.
-   Keep AI activity observable through logs or a user-facing activity
    view.
-   Clearly distinguish recommendations from actions actually executed.
-   Require explicit user approval for privileged, destructive, or
    system-wide changes.
-   Provide safe failure behavior when an AI provider, model, or KACS
    service is unavailable.
-   Do not make core desktop usability depend on an online AI provider.

## 6. UI/UX Quality Requirements

The final experience should feel like a coherent operating system, not a
collection of unrelated applications.

-   Preserve Kali's familiar interaction patterns and responsiveness.
-   Use KACS branding consistently without cluttering the desktop.
-   Avoid oversized controls, unnecessary panels, excessive animations,
    and decorative UI that harms usability.
-   Maintain readable typography, clear hierarchy, and sensible spacing.
-   Use consistent icons and avoid low-quality or mismatched icon sets.
-   Support normal desktop workflows with keyboard and mouse.
-   Keep resource usage appropriate for a desktop operating system.
-   Do not sacrifice accessibility or usability for a "hacker"
    aesthetic.

## 7. Implementation Workflow

Every UI or desktop change must follow this sequence.

### Step 1 --- Inspect

Record the current desktop environment, display manager, panel, theme,
icon theme, wallpaper configuration, boot setup, and relevant
package/configuration dependencies.

### Step 2 --- Map

Identify the supported customization mechanism for each target
component. Map each proposed change to the exact files, packages,
settings, or extension points it affects.

### Step 3 --- Backup

Back up every configuration that will be changed. Keep a clear
restoration path. Do not modify a system component if a safe rollback
cannot be defined.

### Step 4 --- Apply One Change

Make one small, isolated change at a time. Avoid combining branding,
desktop behavior, service integration, and package changes into one
large operation.

### Step 5 --- Validate

Check the affected component and the surrounding desktop workflow.
Confirm that login, session startup, panel behavior, application
launching, notifications, file management, and relevant system controls
still work.

### Step 6 --- Record

Document changed files, commands, packages, screenshots where useful,
test results, known limitations, and rollback instructions.

### Step 7 --- Continue

Proceed to the next change only after the current change passes
validation. If a regression appears, stop and restore the last
known-good state before continuing.

## 8. AI Agent Operating Rules

Any coding or system agent working on KACS UI must obey these rules:

-   Read this document and inspect the repository before editing.
-   Inspect the actual target Kali installation before proposing
    desktop-specific changes.
-   Do not assume a desktop environment, package version, path, or
    configuration format.
-   Do not create a replacement desktop shell or a new UI framework for
    existing desktop functionality.
-   Do not delete or overwrite existing assets, configuration, or
    working components without explicit scope and a verified backup.
-   Do not perform broad cleanup, unrelated refactoring, or mass
    formatting.
-   Do not change package sources, remove Kali packages, or replace core
    desktop packages as part of a branding task.
-   Do not run privileged or destructive commands without explicit user
    authorization.
-   Keep changes limited to the assigned task.
-   Report what was inspected, what changed, what was tested, and what
    remains unresolved.
-   If the requested change conflicts with the existing architecture or
    cannot be safely performed, stop and explain the conflict instead of
    improvising.

## 9. Out of Scope

Unless separately approved, this UI direction does not authorize:

-   Building a new desktop environment or window manager
-   Replacing Kali's desktop foundation
-   Rewriting the file manager, panel, settings center, or application
    menu
-   Replacing Kali's package management or update mechanisms
-   Removing existing Kali tools or desktop functionality
-   Rebuilding the KACS Autonomous Runtime
-   Making AI mandatory for normal desktop operation
-   Unreviewed system-wide configuration changes

## 10. Acceptance Criteria

The KACS desktop transformation is acceptable when:

1.  The existing Kali desktop environment remains functional.
2.  Login, session startup, window management, panels, menus, and core
    desktop workflows continue to work.
3.  KACS branding is consistently applied using the existing project
    assets where appropriate.
4.  Existing Kali applications and tools remain available.
5.  KACS technology is integrated without duplicating or replacing the
    desktop foundation.
6.  AI and automation activity is observable and privileged actions
    remain under user control.
7.  Changes are documented, tested, and reversible.
8.  No unrelated functionality has been removed or silently changed.

## 11. Project Direction in One Line

**KACS OS = Kali Linux's proven desktop experience + KACS visual
identity + KACS Autonomous and AI technology.**

------------------------------------------------------------------------

**Final rule: Preserve the working foundation. Rebrand it carefully.
Integrate KACS technology incrementally. Never rebuild what already
works.**
