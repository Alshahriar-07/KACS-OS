# systemd Services

Document each custom service: purpose, user/group, capabilities, dependencies, startup ordering, restart policy, sandbox settings, logs, and shutdown behavior. Run services with the minimum privileges required.

## STEP 02 status

- **Implemented / tested base:** Kali live images use systemd as PID 1 and live-config's systemd backend for live-session setup. The STEP 02 VM test records the PID 1 name, `systemctl is-system-running`, and failed-unit count from inside the booted live environment.
- **Enabled for STEP 02:** `NetworkManager.service` is enabled in the chroot hook so the live environment can detect and configure network interfaces. No custom KACS systemd services exist yet.
- **Planned:** restricted privileged system controller, KACS service units, sandboxing, audit logging, and the AI runtime (later steps). No custom service is claimed before implementation and testing.
