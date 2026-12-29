# Installer and Dual-Boot Safety

Installer technology candidates: Debian Installer and Calamares. Select only after prototyping the actual Kali-derived image and partition workflows.

## Safety requirements
- Show detected disks, model, capacity, partition table, filesystem, mount state, and current OS indicators.
- Explain exactly what will be created, resized, or changed.
- Default to manual review; never preselect destructive operations.
- Require explicit confirmation immediately before writing changes.
- Abort on ambiguous disk identity, unsupported encryption, mounted partitions, filesystem errors, or insufficient space.
- Never silently format, repartition, overwrite an existing OS, or change host EFI entries.
- Provide backup warning and recovery guidance.
- Test dual boot against supported Windows/Linux configurations using disposable test disks and virtual machines.

No installer is safe merely because it has a confirmation dialog; partition operations need independent validation and extensive tests.
