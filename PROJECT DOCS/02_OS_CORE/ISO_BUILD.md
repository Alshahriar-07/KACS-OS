# ISO Build — STEP 04 + XFCE Desktop Foundation

> Status: **latest prototype ISO built and boot-tested in QEMU/KVM with UEFI.** This document records the executed build and VM evidence for `2026.4-step04-xfce` (STEP 04 live installer prototype plus unbranded Kali XFCE desktop foundation). Generated images, logs and screenshots live in the ignored `build/output/` directory and are not committed. VMware was not available on the host; QEMU/KVM with OVMF was used. Full KACS desktop rebranding, custom shell, persistence boot, AI runtime and models are not included.

## 1. Build inputs and command

- **Repository:** `D:\KACS OS` on Windows; build runs inside the isolated WSL2 Kali distro `kacs-build` with the repository mounted at `/mnt/d/KACS OS`.
- **Build wrapper:** [os/live-build/build-kacs.sh](../../os/live-build/build-kacs.sh) (`bash "/mnt/d/KACS OS/os/live-build/build-kacs.sh"` as root in WSL2 Kali). Default `KACS_VERSION` is now `2026.4-step04-xfce`.
- **Pinned Kali Live Build upstream:** `https://gitlab.com/kalilinux/build-scripts/kali-live.git` at commit `adb2e38941662f105b57134e0155ec468da294ad` (exact tag `2026.3`).
- **Kali branch / suite:** `kali-last-snapshot`.
- **Build mirror:** `http://http.kali.org/kali`.
- **Architecture / variant / version / hostname:** `amd64` / `kacs` / `2026.4-step04-xfce` / `kacs`.
- **Worktree-only config changes:** ISO application `KACS OS`; ISO publisher `KACS OS project`; ISO volume `KACS_OS`; `--debian-installer none` (installer stage disabled; KACS ships its own installer from STEP 04).
- **Desktop foundation additions:**
  - `os/live-build/kali-config/variant-kacs/package-lists/kacs-desktop.list.chroot`: `kali-linux-core`, `kali-desktop-live`, `kali-desktop-xfce`, plus explicit integration packages `gvfs-backends`, `gvfs-fuse`, `thunar-volman`, `tumbler`, `udisks2`, `xdg-user-dirs`, `libgl1-mesa-dri` (needed because live-build sets `APT::Install-Recommends=false`).
  - `hardware-support.list.chroot`: added `kali-linux-firmware-graphics`, `xserver-xorg-input-all`, `xserver-xorg-video-all`.
  - LightDM drop-ins under `includes.chroot/etc/systemd/system/lightdm.service.d/10-kacs-installer.conf` and `display-manager.service.d/10-kacs-installer.conf` with `ConditionKernelCommandLine=!kacs.installer=1`, so the Install entry keeps VT1 for the KACS installer X session.
  - Updated `zz-kacs-branding.chroot` to verify XFCE/LightDM files, restore `Theme=kacs` after `kali-themes`, enable LightDM and NetworkManager, and write `/etc/kacs-release`.
  - Unmodified `Assest/Wallpaper/*.jpeg` originals are copied to `/usr/share/kacs/assets/wallpapers/` for later rebranding; they are not applied as the default background.
- **Not added:** `kali-linux-default`, `kali-linux-everything`, other desktop environments, duplicate desktop packages, browser, AI runtime/models.
- **Build recovery note:** the initial build was interrupted after the chroot/hook stage. It was resumed from the existing chroot; because the interrupted stage marker skipped kernel installation, `linux-image-amd64` (and its `apparmor` dependency) was installed into the chroot manually and the full binary stage was rebuilt with `lb binary`. The logs are preserved in `build/output/kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso.log` and `build/output/build-console-xfce.log`.

## 2. ISO build results

| Field | Result |
|---|---|
| ISO filename | `kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso` |
| ISO size | `2,365,763,584` bytes |
| SHA-256 | `a08a3f81465e5a567b591f69678401ea71c796a7c399256036fe92e62d35f77c` |
| SHA-512 | `e1d5dc8676456973eb823f29bf610d0e7dd5c01ed51995c5a5735a33abbb5c34643500f148be50548639136746e28f0c9bdc8ac0bb67d25e20ad2599b77f6788` |
| Build date (UTC) | `2026-12-31T14:09:43Z` (artifact assembly timestamp; see `build/output/BUILD_INFO.txt`) |
| Kali base | Kali Linux `kali-last-snapshot` |
| Kernel version | `linux-image-amd64 7.2.15-1kali1` (`/boot/vmlinuz-7.2.15+kali-amd64`) |
| Live Build version | `live-build 1:20250814+kali4` on Kali GNU/Linux Rolling WSL2 |
| Package count in manifest | `1,442` |
| ISO metadata | Application `KACS OS`, publisher `KACS OS project`, volume `KACS_OS` |
| Build logs | `build/output/kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso.log`, `build/output/build-console-xfce.log` |
| Configuration snapshot | `build/output/kacs-live-build-config-2026.4-step04-xfce.tar.gz`, `build/output/auto-config-2026.4-step04-xfce.txt` |
| Other evidence | `build/output/BUILD_INFO.txt`, `build/output/iso-contents-2026.4-step04-xfce.txt`, `build/output/package-manifest-2026.4-step04-xfce.tsv`, `build/output/asset-hashes-before.txt`, `build/output/asset-hashes-after.txt`, `.sha256`, `.sha512sum`, `.size` |
| VM evidence | `build/output/vm-desktop-xfce/` (screenshots, serial log, system info, results JSON, summary) |

### 2.1 Key package versions from the manifest

| Component | Installed version / evidence |
|---|---|
| Kernel | `linux-image-amd64 7.2.15-1kali1`; `linux-binary-7.2.15+kali-amd64 7.2.15-1kali1`; `apparmor 5.0.2-6` |
| XFCE meta | `kali-desktop-xfce 2026.4.4`; `kali-desktop-live`/`kali-linux-core` included from the same variant source |
| Session / window manager / panel / desktop | `xfce4-session 4.20.4-1`, `xfwm4 4.20.0-1`, `xfce4-panel 4.20.8-1`, `xfce4-settings 4.20.5-1` |
| Display manager / greeter | `lightdm 1.33.1-5`, `lightdm-gtk-greeter 2.0.9-5` |
| File manager / terminal | `thunar 4.20.10-1`, `qterminal 2.4.0-1` |
| Network applet / notifications / menu | `network-manager-applet 1.36.0-5`, `xfce4-notifyd 0.9.7-2`, `xfce4-whiskermenu-plugin 2.10.1-1` |
| Integration packages | `gvfs-backends 1.62.0-3+b1`, `gvfs-fuse 1.62.0-3+b1`, `thunar-volman 4.20.0-1`, `tumbler 4.20.2-1`, `udisks2 2.12.0-1`, `xdg-user-dirs 0.20-1`, `libgl1-mesa-dri 26.2.7-1` |
| Graphics / input | `kali-linux-firmware-graphics 2026.4.4`, `xserver-xorg-input-all 1:7.7+26`, `xserver-xorg-video-all 1:7.7+26` |
| Direct profile packages | See [LIVE_BUILD.md](LIVE_BUILD.md) and the full manifest in `build/output/package-manifest-2026.4-step04-xfce.tsv` |

### 2.2 Package changes relative to the STEP 02 base

The manifest increased from 458 packages (STEP 02) to 1,442 packages. The increase is driven by the XFCE desktop stack (`kali-desktop-xfce`, `kali-desktop-live`, `kali-desktop-core`, `kali-linux-core`) and its dependencies, plus the explicit integration packages and the Xorg input/video/firmware additions. `kali-linux-default` and the Kali tool catalog were not added. Some older library/firmware versions from the STEP 02 manifest were superseded by updated versions in this build; exact installed versions are authoritative in the new manifest.

### 2.3 Original asset preservation

All files under `Assest/` were hash-checked before and after the build; `build/output/asset-hashes-before.txt` and `asset-hashes-after.txt` match (`ASSETS_UNCHANGED=YES`). Repository assets were not modified, recolored, cropped or replaced. Build-time derived images remain limited to the existing GRUB/Plymouth/icon conversions. Wallpaper originals are copied byte-for-byte into the ISO under `/usr/share/kacs/assets/wallpapers/` and are not applied as the default desktop background.

## 3. Virtual machine test results

**Virtualizer note:** VMware is not installed on this host. The ISO was boot-tested with QEMU/KVM (`qemu-system-x86 1:11.1.4+ds-1`) and OVMF (`2026.11+ds-1`) with Secure Boot disabled, 3 GB RAM, 2 vCPUs, standard VGA, emulated `e1000` NIC with user-mode networking, ISO attached as CD-ROM, and no virtual disk. Harness: [scripts/desktop_vm_test.py](../../scripts/desktop_vm_test.py). Evidence is in `build/output/vm-desktop-xfce/`.

| # | Check | Status | Evidence / observation |
|---|---|---|---|
| 1 | UEFI boot and serial console login as `kali` | PASS | Serial login succeeded; `system-info.txt` records kernel `7.2.15+kali-amd64` and complete boot |
| 2 | LightDM display manager | PASS | `lightdm` active and enabled; `display-manager.service` points to `lightdm.service`; LightDM and Xorg processes running |
| 3 | XFCE session, window manager, panel and desktop | PASS | `xfce4-session`, `xfwm4`, `xfce4-panel`, `xfdesktop` processes running; screenshot `01-desktop-panel.png` |
| 4 | Application menu (Whisker menu) | PASS | Menu opened; screenshot `02-application-menu.png` |
| 5 | File manager (Thunar) | PASS | Thunar window opened (`Thunar` process); screenshot `03-file-manager.png` |
| 6 | Terminal (qterminal) | PASS | qterminal window opened with `kali@kacs` prompt; screenshot `04-terminal.png` |
| 7 | Network controls | PASS | `NetworkManager` active, `eth0` connected (`Wired connection 1`), `nm-applet` running, `nm-connection-editor` opened; screenshot `05-network-controls.png` |
| 8 | System settings | PASS | `xfce4-settings-manager` opened; screenshot `06-system-settings.png` |
| 9 | Notifications | PASS | `xfce4-notifyd` running; `notify-send` notification visible; screenshot `07-notification.png` |
| 10 | Graphical logout and LightDM greeter | PASS | XFCE logout returned to LightDM greeter; screenshot `08-login-screen.png` shows hostname `kacs` |
| 11 | Graphical re-login as `kali` | PASS | Typed `kali`/`kali` into greeter; new XFCE session detected; screenshot `09-relogin-desktop.png` |
| 12 | Clean shutdown | PASS | `sudo poweroff`; QEMU exited by itself with `rc=0` |
| 13 | KACS release/Plymouth configuration | PASS (config only) | `/etc/kacs-release` has STEP 04 + XFCE desktop fields; `/etc/plymouth/plymouthd.conf` has `Theme=kacs`. Graphical Plymouth/GRUB splash visuals were not captured in this desktop run |
| 14 | Installer entry / LightDM suppression with `kacs.installer=1` | NOT RE-TESTED in this run | Drop-in condition files are present in the image; the Install boot entry and installer workflow were not re-exercised in this desktop run |
| 15 | VMware boot | NOT RUN | VMware is not installed on this host; QEMU/KVM was used instead |

### 3.1 Screenshots

All screenshots are 1280×800 PNG captures in ignored `build/output/vm-desktop-xfce/`:

- `01-desktop-panel.png` — XFCE desktop, panel, icons and default Kali wallpaper
- `02-application-menu.png` — Whisker application menu open
- `03-file-manager.png` — Thunar file manager window
- `04-terminal.png` — qterminal showing `(live)kali@kacs:~$`
- `05-network-controls.png` — Network Connections editor
- `06-system-settings.png` — XFCE Settings manager
- `07-notification.png` — desktop notification ("Desktop foundation test")
- `08-login-screen.png` — LightDM greeter after logout
- `09-relogin-desktop.png` — desktop after graphical re-login

Also stored: `results.json`, `summary.txt`, `system-info.txt`, `gui-env.txt`, `serial.log`, `serial-tail.txt`, `qemu-command.txt`.

## 4. Known limitations and remaining blockers

- **VMware not tested:** no VMware installation on the host; only QEMU/KVM UEFI evidence exists.
- **Unbranded desktop:** XFCE uses default Kali wallpaper/theme/Whisker entries; KACS wallpaper, icon, greeter, panel and custom shell theming are deferred to the next desktop stage. KACS assets are staged unmodified in `/usr/share/kacs/assets/wallpapers/`.
- **Installer entry not re-tested in this run:** LightDM suppression for `kacs.installer=1` is configured via systemd drop-ins, but the Install entry/installer workflow was not re-booted here. Do not claim combined desktop+installer boot pass without a separate VM run.
- **Physical hardware untested:** QEMU/OVMF virtual hardware does not prove physical USB, Wi-Fi, GPU, audio, input or firmware behavior (OQ-013). Secure Boot is unsupported (OQ-004).
- **Persistence still absent:** no persistence boot entry/config in the ISO (OQ-003).
- **Plymouth/GRUB visual evidence:** configuration is present, but this desktop run captured desktop application screens; it did not capture the GRUB menu or Plymouth splash frames.
- **No AI runtime/models, browser, or custom KACS shell:** only the XFCE desktop foundation is present.
- **Not bit-for-bit reproducible or release-signed:** snapshot/inputs and manifest are recorded (OQ-001, OQ-015).

## 5. Reproduction

```bash
# From WSL2 Kali (kacs-build), repository at /mnt/d/KACS OS:
bash "/mnt/d/KACS OS/os/live-build/build-kacs.sh"

# Desktop VM test (QEMU/KVM + OVMF):
python3 "/mnt/d/KACS OS/scripts/desktop_vm_test.py" \
  --iso /root/kacs/output-xfce/kali-linux-2026.4-step04-xfce-live-kacs-amd64.iso \
  --out-dir /root/kacs/vm-runs-xfce \
  --name vm-desktop-uefi
```

Build inputs and key verification are in [KALI_BASELINE.md](KALI_BASELINE.md); test methodology is in [TEST_STRATEGY.md](../15_TESTING/TEST_STRATEGY.md); status is summarized in [PROJECT_STATUS.md](../../PROJECT_STATUS.md).

## 6. Historical STEP 02 baseline

The STEP 02 prototype (`kali-linux-2026.4-step02-live-kacs-amd64.iso`, 458 packages, no desktop/installer) was built on 2026-12-30 with the same pinned upstream commit and snapshot inputs. Its artifacts remain in ignored `build/output/` (`*.sha256`, logs, manifest, config snapshot), and its VM boot test was not recorded. The `2026.4-step04` installer build was produced separately by the STEP 04 installer work; the `2026.4-step04-xfce` build above is the latest combined installer + desktop-foundation image.
