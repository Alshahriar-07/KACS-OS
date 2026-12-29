# Kali Integration

Pin a tested Kali repository snapshot for reproducible builds. Track package sources, versions, licenses, firmware, and architecture support. Do not assume a package name from an informal tool list is the repository package name.

Validate with repository metadata and package inspection before adding packages to image manifests.

## STEP 02 baseline

- The STEP 02 prototype pins the upstream `kali-live` build-scripts commit `adb2e38941662f105b57134e0155ec468da294ad` (tag `2026.3`) and resolves packages from the `kali-last-snapshot` suite (Release date `Thu, 17 Dec 2026 04:03:06 UTC`).
- Architecture: `amd64` only. Repository areas: `main contrib non-free non-free-firmware`.
- Archive keyring verification and exact build tool versions are recorded in [KALI_BASELINE.md](KALI_BASELINE.md); installed package versions are recorded in the generated manifest in ignored `build/output/` and summarized in [ISO_BUILD.md](ISO_BUILD.md).
- Package names were verified against the live snapshot repository during the build; no full Kali tool catalog is preinstalled. Optional tool catalog validation remains OQ-014.
- Existing STEP 01 decisions are unchanged; this baseline records implementation evidence rather than changing product decisions.
