# Kali Tool Catalog Policy

KACS should include a curated, verified catalog rather than preinstalling every tool. Package Center metadata must include:
- Display name and exact package name.
- Category and purpose.
- Repository/source and version.
- License and attribution.
- Dependencies and install size.
- Architecture support.
- Preinstalled or optional status.
- Integration and verification status.

Validate every package name and availability against the selected Kali repository snapshot (`apt-cache policy`, `apt show`, and repository metadata) before adding it to a release manifest. Names in research lists may differ from Debian/Kali package names or may be unavailable.

Only use tools in authorized labs or explicitly approved scope.
