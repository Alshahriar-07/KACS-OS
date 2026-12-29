# Hardware, Storage, and Network Services

Hardware service reports device/driver state. Storage service manages mount state and quotas. Network service reports interfaces, DNS, routes, VPN, and firewall state.

Each service needs explicit ownership, privilege, API schema, error handling, audit events, and integration tests. Do not report a security state as active unless it is verified from the system.
