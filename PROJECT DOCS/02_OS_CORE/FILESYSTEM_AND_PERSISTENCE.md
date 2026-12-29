# Filesystem and Persistence

Candidate live design: SquashFS read-only base plus OverlayFS writable layer. Candidate persistent storage: ext4, optionally inside LUKS2. Validate persistence behavior, encryption recovery, interrupted shutdown, and full-volume handling.

Do not treat persistence as a backup. Provide export/backup guidance.
