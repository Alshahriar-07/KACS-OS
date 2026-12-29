# System Architecture

## Logical layers
1. Boot and OS foundation.
2. Desktop/session layer.
3. System services and privileged controller.
4. AI runtime and local inference.
5. Security tools and Package Center.
6. Research workspace and evidence/reporting.

## Trust boundaries
The unprivileged agent runtime is separated from privileged OS services. The desktop is not itself a security boundary. External content is untrusted. Host storage is isolated and read-only by default.

## Candidate stack
Kali Linux, systemd, GRUB2, SquashFS/OverlayFS, Rust controller, Python agent runtime, SQLite, typed event stream, Tauri/React shell, and Playwright isolated browser automation. Validate each choice with prototypes.
