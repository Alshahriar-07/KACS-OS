# Test Strategy

## Layers

Unit tests for policies, schemas, paths, and state transitions; integration tests for agent/controller/storage/network; system tests for desktop lifecycle; boot and persistence tests; installer tests on disposable disks; model benchmarks; hardware compatibility tests; security tests for privilege boundaries, prompt injection, secrets, and path confinement.

## STEP 02 boot-test procedure

The first live prototype is tested with QEMU/KVM inside the isolated WSL2 Kali build environment. The harness is [scripts/vm_boot_test.py](../../scripts/vm_boot_test.py); it does not modify the ISO or original assets.

- **Firmware/machine:** OVMF UEFI (`OVMF_CODE_4M.fd`, per-run copy of `OVMF_VARS_4M.fd`), Secure Boot disabled, QEMU/KVM `-cpu host`, 3 GB RAM, 2 vCPUs, standard VGA, emulated `e1000` NIC with user-mode networking, ISO attached as CD-ROM, no virtual disk.
- **Default live test:** capture periodic VGA screenshots to verify the GRUB menu/artwork; wait for serial console login; log in as the Kali live user `kali`; run diagnostic commands over serial (`uname`, `/proc/cmdline`, PID 1, systemd state/failed units, root and live-medium mounts, block devices, network link/address/NetworkManager state/DNS, gateway ping, DNS lookup, HTTP check, `/etc/issue`, `/etc/kacs-release`, Plymouth config/theme files); list `/run/live/medium`; issue `sudo reboot`, wait for a fresh login prompt, log in again and confirm a new uptime; issue `sudo poweroff` and confirm QEMU exits by itself.
- **Failsafe/diagnostic test:** select `Advanced / diagnostic options` → failsafe entry using QEMU monitor key events; verify login and capture `/proc/cmdline`, kernel, PID 1, systemd state and diagnostics; then shut down cleanly.
- **Evidence retention:** serial logs, screenshots (PNG), diagnostics text, QEMU command line, summaries and exit status are written under ignored `build/output/vm-*` and summarized in [ISO_BUILD.md](../02_OS_CORE/ISO_BUILD.md) and [PROJECT_STATUS.md](../../PROJECT_STATUS.md).
- **Status labels:** Implemented = present in image/config; Tested = observed in the VM run; Partially implemented = some pieces exist/behave but a required part is missing; Planned = not built yet; Blocked = cannot proceed without decision/environment.

## What this test does not prove

- Physical USB boot, firmware quirks, or host hardware compatibility (OQ-013).
- Wi-Fi, Bluetooth, GPU, audio, input, suspend/resume or laptop-specific behavior.
- Secure Boot support (OQ-004) or legacy BIOS behavior unless a separate BIOS run is recorded.
- Bit-for-bit ISO reproducibility, release signing, persistence, installer, desktop, AI runtime, or model behavior.
- Any claim must be backed by the executed evidence; untested items stay **Planned** or **Partially implemented**.

## STEP 04 + XFCE desktop test procedure and executed results

The XFCE foundation build (`2026.4-step04-xfce`) is tested by [scripts/desktop_vm_test.py](../../scripts/desktop_vm_test.py) in QEMU/KVM with UEFI OVMF (`OVMF_CODE_4M.fd`, per-run copy of `OVMF_VARS_4M.fd`), Secure Boot disabled, 3 GB RAM, 2 vCPUs, standard VGA, emulated `e1000` NIC with user-mode networking, ISO as CD-ROM, no virtual disk. Harness actions:

- Boot from ISO, log in on the serial console as `kali`; wait for LightDM/XFCE session processes; capture system info (release fields, Plymouth theme, LightDM/NetworkManager state, session/WM/panel/desktop/Xorg processes, package versions, network devices, login sessions).
- Capture the desktop/panel, open the Whisker menu, launch Thunar, qterminal, `nm-connection-editor`, `xfce4-settings-manager`, and send a desktop notification (`notify-send`); capture screenshots for each and verify the app processes.
- Log out through `xfce4-session-logout`, verify the LightDM greeter appears, capture the login screen, type `kali`/`kali` with QEMU key events, verify a new XFCE session, wait for the wallpaper to redraw, and capture the re-login desktop.
- Run `sudo poweroff` and confirm QEMU exits cleanly.

Executed result (2026-12-31): **PASS** — serial login, session processes, desktop/panel, menu, file manager, terminal, network controls, settings, notification, greeter, re-login and shutdown all passed. Screenshots/logs are in ignored `build/output/vm-desktop-xfce/`. VMware was not installed on the host and was not tested; physical hardware, graphical GRUB/Plymouth splash capture and the combined Install-entry boot with LightDM drop-ins were not part of this run.

## Release gates

Reproducible build, supported-hardware boot tests, data-preservation tests, security review, package/license manifest, model evaluation report, checksums, and known limitations.

## Executed STEP 02 results

See [ISO_BUILD.md](../02_OS_CORE/ISO_BUILD.md) and [PROJECT_STATUS.md](../../PROJECT_STATUS.md). Results distinguish verified build artifacts from untested physical hardware and later-step features. The STEP 02 VM boot test is **not recorded** (no `vm-*` evidence in `build/output/`).

## STEP 03 storage test procedure and executed results

Tests live in `tests/storage_step03/` (Python 3 standard library `unittest`). They inject fake command runners (`support.py`) and use temporary directories so no real block device, mount, or host file is changed. Run:

```text
python -m unittest discover -s tests/storage_step03 -t . -v
python -m unittest discover -s tests -v
```

### Scenario coverage (executed host unit tests)

| # | Scenario | Test coverage | Result / limit |
|---|---|---|---|
| 1 | Live USB without persistence | `LiveUsbTests.test_scenario_1_live_usb_without_persistence` | PASS (fixture; no ISO boot) |
| 2 | Live USB with persistence | `LiveUsbTests.test_scenario_2_live_usb_with_persistence` | PASS (fixture; no ISO boot) |
| 3 | Persistence recovery after reboot | `PersistenceRecoverySimulationTests.test_scenario_3_simulated_reboot_restores_persistence` + fallback tests | PASS for simulated re-probe; **actual reboot not executed** |
| 4 | Full installation on HDD/SSD | `FullInstallationTests.test_scenario_4_full_install_on_hdd_ssd` | PASS for detection/mode classification only; installer not implemented |
| 5 | Full installation on USB | `FullInstallationTests.test_scenario_5_full_install_on_usb` | PASS for detection/mode classification only; installer not implemented |
| 6 | Host read-only access | `HostReadOnlyTests` | PASS (fake runner; no real host mount) |
| 7 | Permission-controlled KACS workspace | `WorkspacePermissionTests` (+ CLI flow) | PASS except symlink test skipped on Windows (no symlink privilege) |
| 8 | USB disconnection handling | `DisconnectionTests` | PASS for graceful command failures/re-probe; physical disconnect not executed |
| 9 | Filesystem compatibility | `FilesystemCompatibilityTests` | PASS for matrix/NTFS fail-closed logic (fake `ntfsinfo`) |
| 10 | Storage safety/destructive protection | `SafetyAndDestructiveProtectionTests`, `CliUiTests` | PASS for guards, confirmations, protected paths; no destructive command exists |

### Executed results (2026-12-30, STEP 03)

- `python -m unittest discover -s tests/storage_step03 -t . -v` → 42 tests run, OK (1 skipped: Windows symlink creation requires privilege).
- `python -m unittest discover -s tests -v` → latest run in the workspace: 119 tests run, OK (1 skipped). This includes STEP 01 repository-integrity tests and other test modules present in the workspace (count varies as unrelated workspace files change); STEP 03's contribution is the 42 storage tests.
- `python scripts/validate_repo.py` → 9 checks, 0 failures, 7 warnings in the latest run. The warnings were lowercase asset-path references in separately added `UI OD.md`, not STEP 03 files (since corrected).
- No ISO build, VM boot, physical USB, or installer execution was performed in STEP 03. Boot-mode, reboot recovery, and full-install results remain unverified beyond the fixture-based logic tests above.
