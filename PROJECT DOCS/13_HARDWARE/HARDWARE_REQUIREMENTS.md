# Hardware Requirements

Initial planning targets (not verified minimums):
- x86_64 CPU.
- 8 GB RAM as a minimum target; 16 GB recommended.
- USB 3.0 boot media.
- 64 GB USB candidate for model-inclusive image and persistence headroom.
- GPU acceleration optional; CPU fallback required.

Actual requirements depend on desktop, model quantization, context size, browser workload, and selected tools. Maintain tested device matrices for Intel/AMD/NVIDIA graphics, Wi-Fi chipsets, laptops, desktops, UEFI, and any claimed legacy support.

## STEP 02 evidence and limits

- **Build/test host (not a product requirement):** Windows 11 Pro host with Intel i5-9400F, 16 GB RAM, WSL2 Kali build VM with 8 GB allocated RAM and a 60 GB virtual disk; QEMU/KVM test VM used 3 GB RAM, 2 vCPUs, no virtual disk (ISO-only), OVMF UEFI firmware, standard VGA and an emulated `e1000` NIC.
- **Tested prototype scope:** amd64 UEFI live boot in a virtual machine. The VM test is evidence for the virtual hardware only. It does **not** prove physical USB compatibility, firmware behavior, Wi-Fi/GPU/audio hardware support, or performance on an 8 GB physical machine.
- **Image size:** measured ISO size is recorded in the ignored `build/output/BUILD_INFO.txt` and summarized in [ISO_BUILD.md](../02_OS_CORE/ISO_BUILD.md). No AI model weights are included in the STEP 02 image.
- **Still unverified:** minimum RAM for a future desktop + browser + AI runtime, GPU acceleration, target Wi-Fi chipsets, USB media compatibility, and the 8 GB/64 GB planning targets (OQ-012, OQ-013, OQ-011). Do not treat these planning targets as validated minimums.

## STEP 03 storage/hardware evidence and limits

- **Implementation target:** Linux storage probes use `lsblk`, `/proc/cmdline`, `/proc/mounts`, and standard mount utilities; optional `ntfsinfo` (ntfs-3g) is required to verify NTFS hibernation/dirty state (missing tool fails closed to read-only); optional `smartctl` (smartmontools) reports SMART health when available.
- **Tested:** only with host-side Python unit tests using injected command/mount fixtures and temporary directories on Windows. No real block devices were touched.
- **Not verified:** physical USB detection/capacity, `lsblk` output on target Kali kernels, NTFS mounts/hibernation handling on real Windows volumes, SMART reporting on target SSDs/USBs, mount/unmount/eject/fsck on real hardware, USB hot-unplug events, and kernel-level workspace write confinement (OQ-007, OQ-013).
- **Dependency note:** STEP 03 added no third-party Python packages; the storage subsystem uses the Python 3 standard library only. No background daemon is added.

## STEP 04 installer storage/firmware requirements and limits

- **Install targets (advertised by the installer, not physically validated):** internal HDD/SATA SSD, NVMe, USB, and virtual disks (`vd*`), on x86_64 systems booting in UEFI or legacy BIOS. Minimum target size is enforced by the planner: UEFI needs a 256 MiB+ ESP and an 8 GiB+ root partition; swap is optional (0 or at least 256 MiB); separate `/home` is optional (at least 1 GiB). Automatic dual-boot does **not** resize existing partitions and requires pre-existing free unallocated space.
- **Firmware:** UEFI requires writable EFI variables/NVRAM for the `KACS` boot entry (or an existing empty/absent `EFI/BOOT` fallback directory); Secure Boot must be disabled (unsigned stock Kali kernel, OQ-004). BIOS requires a BIOS Boot partition on GPT or a post-MBR gap on MBR. Physical firmware, CSM, and laptop NVRAM quirks are unverified (OQ-013).
- **Tested:** QEMU/KVM virtual disks with OVMF UEFI and SeaBIOS BIOS, 14 GiB raw virtual disks; loop-device integration tests on WSL2 Kali; host unit/state tests. No physical HDD/SSD/NVMe/USB installation was executed. See [INSTALLER_AND_DUAL_BOOT.md](../02_OS_CORE/INSTALLER_AND_DUAL_BOOT.md) and [ISO_BUILD.md](../02_OS_CORE/ISO_BUILD.md) for what actually ran.
- **Installer runtime footprint:** the installer needs the live ISO plus the target disk; base installation extracts the live squashfs (about 1.2 GB ISO; installed size requires the root minimum above). No network connection is required for installation.
- **Not supported:** LUKS encryption, LVM, btrfs/ZFS, RAID, partition shrinking/resizing, Secure Boot, 32-bit x86 firmware, ARM.
