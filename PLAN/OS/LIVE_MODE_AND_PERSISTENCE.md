# Live Mode and Persistence

## Modes
- Live temporary: changes are discarded at shutdown.
- Live persistent: approved user data/configuration survives reboot.
- Installed: conventional system storage.

## Persistence proposal
An encrypted LUKS2 container backed by ext4 is the candidate for sensitive persistent data. Keep persistence separate from the immutable base image.

## Proposed USB allocation
The current concept is 20 GB OS + 8 GB persistence on a nominal 32 GB USB. This leaves inadequate headroom for partition metadata, EFI, filesystem overhead, and the desired additional 10 GB free space. Do not freeze this layout. Prefer evaluating a 64 GB USB or revising the allocation after measuring the actual image and persistence needs.

## Required tests
Cold boot, reboot, interrupted shutdown, full persistence, encrypted unlock failure, filesystem errors, USB removal, and recovery.
