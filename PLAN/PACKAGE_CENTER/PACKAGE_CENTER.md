# Package Center

Package Center provides a searchable catalog and controlled installation workflow.

## Requirements
- Search, categories, filters, package details, dependencies, size, license, source, and version.
- Verify repository signatures and package metadata.
- Show disk-space impact before install.
- Require confirmation for privileged package changes.
- Log installs, upgrades, removals, and failures.
- Support rollback where the package/system architecture makes it feasible.
- Store large downloads and caches in the approved KACS workspace when available.

Do not bundle every catalog item into the base ISO. Define a minimal preinstalled set only after measured image-size and usability tests.
