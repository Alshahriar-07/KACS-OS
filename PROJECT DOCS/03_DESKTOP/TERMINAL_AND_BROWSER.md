# Terminal and Browser

Terminal integration should use a PTY with explicit session lifecycle and output limits. Browser automation should use Playwright with an isolated profile. Do not attach to personal browser sessions or expose stored cookies by default.
