# Live Build

Kali Live Build is the image pipeline for KACS OS. This document records the STEP 02 foundation that produced the first bootable live prototype.

> Status: **IMPLEMENTED (build pipeline); prototype ISO built.** STEP 04 rebuilt the ISO as `2026.4-step04` adding the graphical installer (custom Python backend + GTK3 wizard) and its minimal Xorg/GTK3/GRUB tooling. The subsequent `2026.4-step04-xfce` build adds the **Kali XFCE desktop foundation** (LightDM, XFCE session, Thunar, qterminal, NetworkManager applet, notifications, settings) while keeping the STEP 04 installer and KACS boot/Plymouth configuration. Exact ISO hashes/sizes and executed VM evidence for the XFCE build are recorded in [ISO_BUILD.md](ISO_BUILD.md) and ignored `build/output/`. Full KACS visual rebranding/custom shell, persistence boot wiring, AI runtime and models are **not included**.

## 1. Pipeline overview

KACS uses the official Kali `kali-live` build-scripts repository with Debian `live-build`. KACS does not fork the bootloader/initramfs stack or build a separate Linux distribution. The wrapper in [os/live-build/build-kacs.sh](../../os/live-build/build-kacs.sh) keeps the upstream checkout clean and applies only KACS inputs in a fresh worktree.

| Stage | Input | Result |
|---|---|---|
| Upstream pin | `adb2e38941662f105b57134e0155ec468da294ad` (`2026.3`) | Reproducible `kali-live` build scripts |
| Branch/suite | `kali-last-snapshot` (Release 2026-12-17 04:03:06 UTC) | Package versions from the pinned snapshot |
| KACS variant overlay | `os/live-build/kali-config/variant-kacs/` | Package lists, chroot hook, includes, live-config/issue |
| Boot inputs | `boot/grub/`, `boot/plymouth/`, `boot/syslinux/` | UEFI GRUB, Plymouth and BIOS Syslinux configuration |
| Asset inputs | Unmodified `Assest/Boot/Bootpage.jpeg`, `Assest/Boot/grub-background.jpeg`, `Assest/icon.png` | GRUB background, Plymouth splash source, icon resource; derived PNGs created at build time only |
| Worktree config patch | ISO metadata + `--debian-installer none` | KACS ISO labels; upstream Debian Installer stage disabled (KACS ships its own installer, ADR-021) |
| Installer overlay (STEP 04) | `installer/kacs_installer/` → `/usr/lib/python3/dist-packages/kacs_installer/`; launchers, systemd unit, `Xwrapper.config`, `kacs-installer.list.chroot` | GTK3 13-step wizard launched only for the `kacs.installer=1` boot entry |
| Desktop foundation (XFCE) | `kacs-desktop.list.chroot` (`kali-linux-core`, `kali-desktop-live`, `kali-desktop-xfce`), explicit integration packages, graphics/input support; LightDM systemd drop-ins; wallpapers copied unmodified to `/usr/share/kacs/assets/wallpapers/` for later rebranding | Unbranded Kali XFCE graphical session on the default live entry; LightDM disabled only when `kacs.installer=1` |
| Live build | `./build.sh --arch amd64 --branch kali-last-snapshot --variant kacs --version 2026.4-step04-xfce --hostname kacs --mirror http://http.kali.org/kali` | Hybrid live ISO |
| Provenance | Wrapper post-processing | ISO copy, log, SHA-256/SHA-512, config snapshot, ISO listing, package manifest, asset-hash before/after check |

Exact pinned inputs, keyring verification, host tool versions and reproduction steps are in [KALI_BASELINE.md](KALI_BASELINE.md). Build commands and executed results are in [ISO_BUILD.md](ISO_BUILD.md).

## 2. Minimal KACS package profile

The STEP 02 base list (`kacs.list.chroot`) remains deliberately minimal: live boot, hardware detection, network connectivity, terminal use, diagnostics, filesystem management and essential administration. The `2026.4-step04-xfce` image additionally installs a separate **XFCE desktop foundation** list (below), but still does **not** install `kali-linux-default`, `kali-linux-everything`, the Kali tool catalog, an SSH server, another desktop environment, or any AI/model packages.

Directly listed packages (`variant-kacs/package-lists/`) and purpose:

| Package | Purpose in the live prototype |
|---|---|
| `kali-defaults` | Kali base defaults and identity |
| `kali-linux-firmware` | Hardware firmware set for network/graphics/audio device detection |
| `network-manager` | Interface management and network detection |
| `systemd-resolved` | DNS resolver integration |
| `wpasupplicant` | WPA/Wi-Fi authentication support |
| `wireless-regdb` | Regulatory domain data for Wi-Fi |
| `iw`, `wireless-tools`, `rfkill`, `ethtool` | Wireless/interface inspection and radio control |
| `iproute2`, `iputils-ping`, `bind9-dnsutils`, `net-tools` | Network configuration and connectivity diagnostics |
| `curl`, `wget`, `ca-certificates` | HTTP tools and CA trust store for diagnostics/downloads |
| `sudo` | Controlled administrative commands for the live user |
| `pciutils`, `usbutils`, `lshw` | PCI/USB/hardware detection diagnostics |
| `htop`, `procps`, `psmisc`, `lsof` | Process and system diagnostics |
| `less`, `nano`, `vim-tiny`, `tmux`, `tree` | Terminal text/file tools and terminal multiplexer |
| `parted`, `gdisk`, `dosfstools`, `e2fsprogs`, `exfatprogs`, `ntfs-3g` | Filesystem inspection and administration tools |
| `kbd`, `console-setup`, `locales`, `tzdata` | Console keyboard, locale and time data |
| `plymouth` | Graphical boot splash using the KACS theme |
| `amd64-microcode`, `intel-microcode`, `console-data` | CPU microcode and console keyboard data (hardware-support override) |
| `! Packages Priority standard` (upstream common list) | Base live system packages |
| live-boot/live-config and Linux kernel packages (upstream live-build stages) | Live boot, live-config, kernel, initramfs |

STEP 04 adds `os/live-build/kali-config/variant-kacs/package-lists/kacs-installer.list.chroot` (not part of the minimal live profile above) so the graphical installer and the installed-system bootloader can run from the live ISO:

| Package | Purpose |
|---|---|
| `xserver-xorg-core`, `xserver-xorg-legacy`, `xserver-xorg-video-vesa`, `xserver-xorg-video-fbdev`, `xserver-xorg-video-intel`, `xserver-xorg-input-libinput`, `xinit`, `xauth`, `x11-xserver-utils` | Minimal Xorg/X11 stack for the full-screen GTK3 wizard (no desktop environment) |
| `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`, `gir1.2-pango-1.0`, `dbus-x11`, `fonts-dejavu-core`, `fonts-ibm-plex` | PyGObject/GTK3 runtime, fonts |
| `rsync` | Live-root fallback base copy (squashfs extraction is the primary path) |
| `squashfs-tools` | `unsquashfs` for base extraction from `/live/filesystem.squashfs` |
| `grub-common`, `grub2-common`, `grub-efi-amd64-bin`, `grub-pc-bin`, `os-prober`, `efibootmgr`, `mtools` | GRUB UEFI and BIOS installation, os-prober dual-boot entries, EFI NVRAM management, FAT manipulation |
| `passwd` | `useradd`/`chpasswd` inside the target chroot |

The XFCE foundation list `os/live-build/kali-config/variant-kacs/package-lists/kacs-desktop.list.chroot` follows the Kali upstream `xfce-light` base without the tool catalog:

| Package | Purpose |
|---|---|
| `kali-linux-core`, `kali-desktop-live`, `kali-desktop-xfce` | Kali live desktop core, live-session integration and XFCE desktop meta-package (pulls LightDM greeter, xfce4-session/xfwm4/panel/desktop, Thunar, qterminal, notifyd, Whisker menu, NetworkManager applet, settings, etc.) |
| `gvfs-backends`, `gvfs-fuse`, `thunar-volman`, `tumbler`, `udisks2`, `xdg-user-dirs`, `libgl1-mesa-dri` | Explicit integration packages because live-build uses `APT::Install-Recommends=false`: volume management, thumbnails, user dirs and software GL |
| `kali-linux-firmware-graphics`, `xserver-xorg-input-all`, `xserver-xorg-video-all` | Graphics firmware and Xorg input/video drivers added to `hardware-support.list.chroot` |

Intentionally excluded: `kali-linux-default`, `kali-linux-everything`, other desktop environments, duplicate desktop packages, browser and AI/model packages. `xfce4-settings-manager` is a binary from the `xfce4-settings` package, not a separate package.

Variant overrides deliberately replace upstream common lists:

- `virtualization.list.chroot`: empty (no guest agents, XRDP or remote-desktop packages).
- `linux-headers.list.chroot`: empty (no kernel headers in the minimal live image).
- `hardware-support.list.chroot`: firmware/microcode/console-data plus `kali-linux-firmware-graphics`, `xserver-xorg-input-all`, `xserver-xorg-video-all` for the desktop build.

The full transitive package list with exact installed versions, sections and summaries is generated into the ignored build artifact `build/output/package-manifest-2026.4-step04-xfce.tsv` (1,442 packages; the STEP 02 base manifest had 458). The summary/count and key package versions are recorded in [ISO_BUILD.md](ISO_BUILD.md). No package is added to the image unless it is directly listed above or pulled as a required dependency of those packages and recorded in that manifest.

## 3. Implementation files

| Path | Responsibility |
|---|---|
| [os/live-build/build-kacs.sh](../../os/live-build/build-kacs.sh) | Pin upstream, create clean worktree, overlay KACS config/assets, patch ISO metadata/installer, copy installer package and installed-system GRUB theme into the overlay, copy unmodified wallpapers for later rebranding, run build, collect provenance and verify asset hashes; default `KACS_VERSION=2026.4-step04-xfce` |
| `os/live-build/kali-config/variant-kacs/package-lists/` | KACS minimal package lists, `kacs-installer.list.chroot` (STEP 04) and `kacs-desktop.list.chroot` (XFCE foundation) |
| `os/live-build/kali-config/variant-kacs/hooks/live/zz-kacs-branding.chroot` | Verify branding, installer and XFCE/LightDM files, chmod launchers, enable `kacs-installer.service`, compile-check installer Python, write `/etc/kacs-release` (STEP 04 + XFCE identity/limitations), restore `Theme=kacs` after `kali-themes`, enable NetworkManager and LightDM, rebuild initramfs |
| `os/live-build/kali-config/variant-kacs/includes.chroot/` | `/etc/issue`, live-config hostname/full name, `/etc/plymouth/plymouthd.conf`, `etc/systemd/system/kacs-installer.service`, LightDM drop-ins (`lightdm.service.d/` and `display-manager.service.d/` with `ConditionKernelCommandLine=!kacs.installer=1`), `etc/X11/Xwrapper.config`, `usr/local/bin/{kacs-installer,kacs-installer-gui,kacs-installer-autostart}`, `/usr/share/kacs/assets/wallpapers/` |
| `installer/kacs_installer/` | STEP 04 installer backend + GTK3 wizard source (copied into the ISO at build time by `build-kacs.sh`) |
| [scripts/desktop_vm_test.py](../../scripts/desktop_vm_test.py) | QEMU/KVM UEFI desktop verification harness (session processes, GUI apps, screenshots, LightDM logout/re-login) |
| `boot/grub/` | KACS UEFI GRUB menu (live, installer, failsafe, utilities), theme and no-background fallback theme |
| `boot/plymouth/` | KACS Plymouth script theme (`bootpage.png` derived from `Assest/Boot/Bootpage.jpeg` at build time) |
| `boot/syslinux/` | BIOS Syslinux menu and live/installer/failsafe entries |

## 4. Known limitations

- **Live temporary session only.** No persistence partition, persistence config, or persistence menu entry exists in the ISO (STEP 03 added templates/validation only). Changes are discarded on shutdown.
- **Installer is a prototype.** The upstream Debian Installer stage is disabled; STEP 04 adds the KACS custom installer (backend + GTK3 wizard) and an **Install KACS OS** menu entry. It supports erase-disk, manual partitioning, dual-boot in unallocated space, and separate USB install; no resizing, LUKS/LVM/btrfs, Secure Boot, or network package installation. See [INSTALLER_AND_DUAL_BOOT.md](INSTALLER_AND_DUAL_BOOT.md). Physical hardware is unverified.
- **Desktop is an unbranded Kali XFCE foundation.** The default live entry now starts LightDM and an XFCE session (Kali wallpaper/branding); KACS visual rebranding, the custom KACS shell and browser are later work. The installer entry still uses its own minimal Xorg session; LightDM is suppressed there by systemd drop-in condition.
- **No AI model artifacts.** No GGUF/Lite/Pro files are included or downloaded by the build.
- **Boot and hardware validation is VM-only.** UEFI QEMU/OVMF evidence does not prove physical USB or Wi-Fi/GPU hardware compatibility.
- **Build sources:** upstream `auto/config` intentionally sets the image's binary package distribution to `kali-rolling` while the chroot is built from `kali-last-snapshot`. Reproducibility is version/snapshot pinned, not yet bit-for-bit or signed.
