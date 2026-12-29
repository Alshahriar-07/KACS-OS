# Host Workspace

The optional host workspace is a user-approved `KACS/` directory on a selected internal volume.

Rules:
- Never create without consent.
- Read-only mount by default.
- Validate filesystem state before enabling writes.
- Confine writes to the KACS directory; reject path traversal and symlink escapes.
- If a Windows volume is hibernated, dirty, or inconsistent, keep it read-only.
- Never touch host EFI, bootloader, OS directories, or unrelated user folders.
- Use USB persistence or temporary session if host workspace is unavailable.
