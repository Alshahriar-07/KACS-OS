# USB Capacity Plan

The earlier target of 20 GB OS + 8 GB persistence on a nominal 32 GB drive conflicts with the desire to retain another 10 GB free. Nominal capacity is not the same as usable filesystem capacity.

Before deciding:
- Build a minimal image and measure compressed and installed sizes.
- Measure both model artifacts and optional package payloads.
- Reserve EFI, boot, filesystem, and recovery overhead.
- Test persistence encryption overhead and update headroom.

A 64 GB USB is the more realistic candidate if both models and persistence must be included, but final sizing must come from measured artifacts. Host workspace should carry large caches and optional apps when the user explicitly enables it.
