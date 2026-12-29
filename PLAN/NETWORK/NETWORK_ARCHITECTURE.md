# Network Architecture

Candidate components: NetworkManager, nftables, DNS resolver, WireGuard, OpenVPN, and proxy configuration.

## Browser/search defaults
- Primary browser: Brave.
- Default search: DuckDuckGo.
- Brave Shields enabled.
- Firefox may be offered as an optional secondary browser.
- Do not configure Google as the default search engine.

## Agent browser
Use Playwright with an isolated agent-owned browser profile. Never silently reuse the user's personal browser profile, cookies, or saved credentials.

## VPN
Provide client configuration and status only. KACS does not itself provide a VPN subscription or free VPN service. Include clear routing, DNS, and kill-switch status, with fail-safe behavior and user control.
