# Installer and Dual-Boot

Debian Installer and Calamares are candidates; select only after a working prototype with the chosen image.

Requirements: show exact disk and partition changes; no destructive defaults; require explicit final confirmation; abort on ambiguous disk identity, mounted/dirty/unsupported volumes, or filesystem errors. Never silently format, resize, repartition, overwrite an OS, or alter EFI entries. Test only on disposable disks/VMs before real-world use.
