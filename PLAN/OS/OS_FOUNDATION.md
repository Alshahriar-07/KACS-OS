# OS Foundation

## Candidate foundation
- Kali Linux rolling base, pinned to a tested snapshot/release for each build.
- Kali kernel and supported firmware packages.
- systemd, GRUB2, initramfs-tools.
- SquashFS read-only base and OverlayFS writable session layer for live mode.
- ext4 for persistence, with optional LUKS2 encryption.

## Validation
Confirm current Kali Live Build support, package availability, boot behavior, firmware licensing, UEFI/Secure Boot implications, and update strategy before committing to the design.
