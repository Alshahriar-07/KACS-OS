# USB Capacity and Layout

The proposed 20 GB OS + 8 GB persistence on nominal 32 GB USB is not approved because it conflicts with the requested additional 10 GB free space and leaves insufficient overhead.

Measure the actual image, both model artifacts, EFI/boot partitions, filesystem overhead, and persistence needs. A 64 GB drive is a more realistic candidate if models and persistence are included, but final sizing must be based on measured artifacts.
