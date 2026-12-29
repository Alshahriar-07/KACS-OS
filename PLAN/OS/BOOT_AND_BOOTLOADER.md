# Boot and Bootloader

GRUB2 is the current candidate. Boot menu should present:
1. KACS OS — Live / Persistent Use
2. Install KACS OS

Provide clear labels for persistence availability and safe fallback. Use the existing `assest/Boot/Bootpage.jpeg` and `assest/Boot/grub-background.jpeg` as the current visual source files. Validate image format, dimensions, readability, and licensing before integration.

Test UEFI and legacy BIOS only if supported by the selected build strategy. Do not promise Secure Boot support until signed boot-chain validation is complete.
