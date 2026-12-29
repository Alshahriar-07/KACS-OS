# Installer and Dual-Boot

Installer selection, partition preview, confirmation, and dual-boot safety remain unresolved planning work (OQ-002, ADR-003, ADR-004).

## STEP 02 status

- **Not implemented:** no installer, installer menu entry, partition editor, or dual-boot handling exists in the STEP 02 prototype.
- The build wrapper explicitly disables the upstream Debian Installer stage (`--debian-installer none`) and the KACS boot menus contain no installer entry, so the ISO cannot silently start or imply an install workflow.
- **Planned:** evaluate installer options and a disposable-disk safety matrix in a later step; do not claim installation or existing-OS protection from this prototype.
