# Kernel and Drivers

Use the selected Kali kernel and required firmware. Maintain a hardware compatibility matrix for graphics, Wi-Fi, Bluetooth, storage, audio, and input devices. Unsupported devices need clear diagnostics and safe fallback behavior.

## STEP 02 baseline

- **Kernel:** Kali `linux-image-amd64` metapackage from `kali-last-snapshot`, resolved for this build to `linux-binary-7.2.15+kali-amd64` (`7.2.15-1kali1`, Linux 7.2.15). The live VM test records `uname -r` and `/proc/cmdline` from the booted system.
- **Initramfs:** Debian/Kali `initramfs-tools` (`0.151`) built inside the chroot. The KACS hook rebuilds initramfs so the custom Plymouth theme is available in early boot. No custom kernel patches or out-of-tree modules exist.
- **Firmware and microcode:** `kali-linux-firmware` metapackage (wireless, graphics, audio and other non-free firmware), `amd64-microcode`, `intel-microcode`, and `console-data` are included. Xorg input/video driver packages are omitted because STEP 02 has no desktop session.
- **Virtual-machine test hardware:** QEMU/KVM with OVMF UEFI firmware, `host` CPU model, 3 GB RAM, 2 vCPUs, standard VGA, and an emulated `e1000` network adapter. This validates kernel/initramfs boot, overlay live filesystem, systemd, terminal and network detection in a VM only.
- **Not yet tested:** physical Wi-Fi/Bluetooth/GPU/audio/input hardware, laptops, USB-attached devices, suspend/resume, Secure Boot signed kernel chain, and legacy BIOS boot (unless separately recorded in [ISO_BUILD.md](ISO_BUILD.md)). Hardware compatibility remains OQ-013.
- **Planned for later steps:** desktop graphics/input drivers (Xorg/XFCE), hardware-profile detection policy (KOS-012), and a tested device matrix.
