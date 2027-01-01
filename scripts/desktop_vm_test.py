#!/usr/bin/env python3
"""KACS OS desktop-foundation QEMU boot test.

Boots the built ISO through UEFI (OVMF), waits for the Kali XFCE live desktop,
captures screenshots of the desktop, panel, application menu, file manager,
terminal, network controls, notifications, system settings and login screen,
and records process/session evidence over the serial console.

This is a test harness only; it does not modify the ISO or original assets.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vm_boot_test import VmRun, login, run_command_block, sudo_command  # noqa: E402


SYSTEM_COMMANDS = [
    "echo KACS_HOSTNAME=$(hostname)",
    "echo KACS_KERNEL=$(uname -r)",
    "echo KACS_CMDLINE=$(cat /proc/cmdline)",
    "echo KACS_OS_PRETTY=$(grep '^PRETTY_NAME=' /etc/os-release | cut -d= -f2-)",
    "echo KACS_RELEASE_STEP=$(grep '^KACS_OS_STEP=' /etc/kacs-release)",
    "echo KACS_RELEASE_DESKTOP=$(grep '^KACS_OS_DESKTOP=' /etc/kacs-release)",
    "echo KACS_PLYMOUTH_THEME=$(grep -E '^Theme=' /etc/plymouth/plymouthd.conf)",
    "echo KACS_LIGHTDM_ACTIVE=$(systemctl is-active lightdm 2>&1)",
    "echo KACS_LIGHTDM_ENABLED=$(systemctl is-enabled lightdm 2>&1)",
    "echo KACS_DISPLAY_MANAGER=$(readlink -f /etc/systemd/system/display-manager.service 2>&1)",
    "echo KACS_DEFAULT_TARGET=$(readlink -f /usr/lib/systemd/system/default.target 2>&1)",
    "echo KACS_NM_ACTIVE=$(systemctl is-active NetworkManager 2>&1)",
    "echo KACS_SESSION_PID=$(pgrep -u kali -x xfce4-session | head -1)",
    "echo KACS_WM=$(pgrep -u kali -x xfwm4 | head -1)",
    "echo KACS_PANEL=$(pgrep -u kali -x xfce4-panel | head -1)",
    "echo KACS_DESKTOP=$(pgrep -u kali -x xfdesktop | head -1)",
    "echo KACS_XORG=$(pgrep -x Xorg | head -1)",
    "echo KACS_LIGHTDM_PROC=$(pgrep -x lightdm | head -1)",
    "echo KACS_GREETER=$(pgrep -f lightdm-gtk-greeter | head -1)",
    "echo KACS_NOTIFYD=$(pgrep -u kali -x xfce4-notifyd | head -1)",
    "echo KACS_NM_APPLET=$(pgrep -u kali -x nm-applet | head -1)",
    "echo KACS_XFCE4_PACKAGE=$(dpkg-query -W -f='${Package} ${Version}' kali-desktop-xfce 2>/dev/null)",
    "echo KACS_XFCE4_SESSION_PACKAGE=$(dpkg-query -W -f='${Package} ${Version}' xfce4-session 2>/dev/null)",
    "echo KACS_LIGHTDM_PACKAGE=$(dpkg-query -W -f='${Package} ${Version}' lightdm 2>/dev/null)",
    "echo KACS_THUNAR_PACKAGE=$(dpkg-query -W -f='${Package} ${Version}' thunar 2>/dev/null)",
    "echo KACS_QTERMINAL_PACKAGE=$(dpkg-query -W -f='${Package} ${Version}' qterminal 2>/dev/null)",
    "echo KACS_NETWORK=$(nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device 2>/dev/null | tr '\\n' '|')",
    "echo KACS_LOGIN_SESSION=$(loginctl list-sessions --no-legend 2>/dev/null | tr '\\n' ';')",
    "if [ -e /tmp/kacs-desktop-test ]; then echo KACS_TMP=yes; else echo KACS_TMP=no; fi",
    "echo KACS_THEME_NAME=$(grep -F 'ThemeName' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml | head -1)",
    "echo KACS_ICON_THEME_NAME=$(grep -F 'IconThemeName' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml | head -1)",
    "echo KACS_PANEL_POSITION_XML=$(grep -F 'position' /etc/xdg/xfce4/panel/default.xml | head -1)",
    "echo KACS_PANEL_MODE_XML=$(grep -F '<property name=\"mode\"' /etc/xdg/xfce4/panel/default.xml | head -1)",
    "echo KACS_PANEL_SIZE_XML=$(grep -F '<property name=\"size\"' /etc/xdg/xfce4/panel/default.xml | head -1)",
    "echo KACS_PANEL_PLUGIN_COUNT=$(grep -c 'property name=\"plugin-[0-9]' /etc/xdg/xfce4/panel/default.xml)",
    "echo KACS_WHISKER_ICON=$(grep '^button-icon=' /etc/xdg/xfce4/whiskermenu/defaults.rc)",
    "echo KACS_SHORTCUT_SUPER_SHIFT_S=$(grep -c 'Super&gt;&lt;Shift&gt;s' /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml)",
    "echo KACS_QTERMINAL_SCHEME=$(grep '^colorScheme=' /etc/xdg/qterminal.org/qterminal.ini)",
    "echo KACS_QTERMINAL_FONT=$(grep '^fontFamily=' /etc/xdg/qterminal.org/qterminal.ini)",
    "echo KACS_LIGHTDM_GREETER=$(grep -E '^(theme-name|icon-theme-name|background|default-user-image) =' /etc/lightdm/lightdm-gtk-greeter.conf | tr '\\n' '|')",
    "echo KACS_WALLPAPER_FILE=$(test -f /usr/share/kacs/assets/wallpapers/Default.jpeg && echo yes || echo no)",
    "echo KACS_THEME_CSS=$(test -f /usr/share/themes/KACS-Dark/gtk-3.0/gtk.css && echo yes || echo no)",
    "echo KACS_ICON_CACHE=$(test -f /usr/share/icons/KACS/icon-theme.cache && echo yes || echo no)",
]

RUNTIME_DESKTOP_COMMANDS = [
    ". /tmp/kacs_gui_env; echo KACS_THEME_RUNTIME=$(xfconf-query -c xsettings -p /Net/ThemeName 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_ICON_THEME_RUNTIME=$(xfconf-query -c xsettings -p /Net/IconThemeName 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_XFWM_THEME_RUNTIME=$(xfconf-query -c xfwm4 -p /general/theme 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_COMPOSITING_RUNTIME=$(xfconf-query -c xfwm4 -p /general/use_compositing 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_PANEL_POSITION_RUNTIME=$(xfconf-query -c xfce4-panel -p /panels/panel-1/position 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_PANEL_MODE_RUNTIME=$(xfconf-query -c xfce4-panel -p /panels/panel-1/mode 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_PANEL_SIZE_RUNTIME=$(xfconf-query -c xfce4-panel -p /panels/panel-1/size 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_PANEL_ICON_SIZE_RUNTIME=$(xfconf-query -c xfce4-panel -p /panels/panel-1/icon-size 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_PANEL_WINDOWS=$(xwininfo -root -tree 2>/dev/null | grep -i 'xfce4-panel' | head -4 | tr '\\n' '|')",
    ". /tmp/kacs_gui_env; echo KACS_SCREEN_GEOMETRY=$(xrandr --current 2>/dev/null | grep -m1 ' connected' | tr '\\n' '|')",
    ". /tmp/kacs_gui_env; echo KACS_PANEL_GEOMETRY=$(for id in $(xdotool search --class xfce4-panel 2>/dev/null); do xwininfo -id $id 2>/dev/null | grep -E 'Absolute upper-left X|Absolute upper-left Y|Width:|Height:' | tr '\\n' ' '; echo; done | head -3 | tr '\\n' '|')",
    ". /tmp/kacs_gui_env; echo KACS_WALLPAPER_RUNTIME=$(xfconf-query -c xfce4-desktop -p /backdrop/screen0/monitor0/workspace0/last-image 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_WALLPAPER_RUNTIME_LEGACY=$(xfconf-query -c xfce4-desktop -p /backdrop/screen0/monitor0/image-path 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_THEME_FILES=$(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -c 'last-image')",
    ". /tmp/kacs_gui_env; echo KACS_SHORTCUT_SUPER_SHIFT_S_RUNTIME=$(xfconf-query -c xfce4-keyboard-shortcuts -p '/commands/default/<Super><Shift>s' 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_SHORTCUT_SUPER_E_RUNTIME=$(xfconf-query -c xfce4-keyboard-shortcuts -p '/commands/default/<Super>e' 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_SHORTCUT_SUPER_R_RUNTIME=$(xfconf-query -c xfce4-keyboard-shortcuts -p '/commands/default/<Super>r' 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_SHORTCUT_SUPER_L_RUNTIME=$(xfconf-query -c xfce4-keyboard-shortcuts -p '/commands/default/<Super>l' 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_SHORTCUT_SUPER_D_RUNTIME=$(xfconf-query -c xfce4-keyboard-shortcuts -p '/xfwm4/default/<Super>d' 2>&1)",
    ". /tmp/kacs_gui_env; echo KACS_SHORTCUT_ALT_TAB_RUNTIME=$(xfconf-query -c xfce4-keyboard-shortcuts -p '/xfwm4/default/<Alt>Tab' 2>&1)",
]

GUI_ENV_COMMAND = (
    "PID=$(pgrep -u kali -x xfce4-session | head -1); "
    "tr '\\0' '\\n' < /proc/$PID/environ "
    "| grep -E '^(DISPLAY|XAUTHORITY|DBUS_SESSION_BUS_ADDRESS)=' "
    "| sed 's/^/export /' > /tmp/kacs_gui_env; "
    "cat /tmp/kacs_gui_env"
)


class DesktopTest:
    def __init__(self, args: argparse.Namespace, run_dir: Path):
        self.args = args
        self.run_dir = run_dir
        self.vm = VmRun(SimpleNamespace(iso=args.iso, firmware=args.firmware), run_dir)
        self.summary: list[str] = []
        self.results: dict[str, object] = {}
        self.ok = False

    def shoot(self, name: str) -> Path:
        assert self.vm.monitor is not None
        ppm = self.run_dir / f"{name}.ppm"
        png = self.run_dir / f"{name}.png"
        self.vm.monitor.screendump(ppm)
        result = subprocess.run(
            ["convert", str(ppm), str(png)],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode == 0 and png.exists():
            ppm.unlink()
            self.results.setdefault("screenshots", []).append(png.name)
            return png
        self.results.setdefault("screenshot_errors", []).append(name)
        return ppm

    def serial_block(self, marker: str, commands: list[str], timeout: float = 60.0) -> str:
        assert self.vm.serial is not None
        return run_command_block(self.vm.serial, marker, commands, timeout)

    def wait_for_session(self, timeout: float = 120.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            out = self.serial_block(
                "SESSION",
                [
                    "echo KACS_SESSION_PID=$(pgrep -u kali -x xfce4-session | head -1)",
                    "echo KACS_WM_PID=$(pgrep -u kali -x xfwm4 | head -1)",
                    "echo KACS_PANEL_PID=$(pgrep -u kali -x xfce4-panel | head -1)",
                ],
                timeout=15.0,
            )
            if "KACS_SESSION_PID=" in out and not re.search(r"KACS_SESSION_PID=\s*$", out, re.M):
                m = re.search(r"KACS_SESSION_PID=(\d+)", out)
                m2 = re.search(r"KACS_WM_PID=(\d+)", out)
                m3 = re.search(r"KACS_PANEL_PID=(\d+)", out)
                if m and m2 and m3:
                    return True
            time.sleep(3.0)
        return False

    def run_gui(self, command: str, process: str | None = None, wait: float = 4.0) -> bool:
        assert self.vm.serial is not None
        self.serial_block(
            "GUI_LAUNCH",
            [f". /tmp/kacs_gui_env; nohup {command} >/tmp/kacs-gui.log 2>&1 & echo KACS_GUI_LAUNCHED=$!"],
            timeout=15.0,
        )
        time.sleep(wait)
        if process is None:
            return True
        out = self.serial_block(
            "GUI_PROC",
            [f"echo KACS_GUI_PROC=$(pgrep -u kali -x '{process}' | head -1)"],
            timeout=15.0,
        )
        running = bool(re.search(r"KACS_GUI_PROC=\d+", out))
        self.results.setdefault("app_processes", {})[process] = running
        self.summary.append(f"app_process_{process}: {'OK' if running else 'FAIL'}")
        return running

    def kill_gui(self, process: str) -> None:
        assert self.vm.serial is not None
        self.serial_block(
            "GUI_KILL",
            [f"pkill -x '{process}' >/dev/null 2>&1 || true; echo KACS_GUI_CLOSED={process}"],
            timeout=15.0,
        )
        time.sleep(1.0)

    def run(self) -> int:
        self.summary.append(f"name: {self.args.name}")
        self.summary.append("firmware: uefi (OVMF, Secure Boot disabled)")
        self.summary.append("virtualizer: QEMU/KVM (VMware is not installed on this host)")
        self.summary.append(f"iso: {self.args.iso}")
        try:
            self.vm.start()
            assert self.vm.serial is not None
            assert self.vm.monitor is not None

            logged_in = login(self.vm.serial, prompt_timeout=self.args.boot_timeout)
            self.summary.append(f"serial_login: {'OK' if logged_in else 'FAIL'}")
            self.results["serial_login"] = logged_in
            if not logged_in:
                return 1

            session_up = self.wait_for_session(timeout=self.args.desktop_timeout)
            self.summary.append(f"xfce_session_processes: {'OK' if session_up else 'FAIL'}")
            self.results["xfce_session_processes"] = session_up
            if not session_up:
                self.shoot("00-session-failed")
                return 1

            # Let the panel, systray, notification daemon and autostart settle.
            time.sleep(10.0)

            system_text = self.serial_block("SYSTEM", SYSTEM_COMMANDS, timeout=90.0)
            (self.run_dir / "system-info.txt").write_text(system_text, encoding="utf-8")
            self.summary.append(
                "system_info_captured: "
                + ("OK" if "KACS_LIGHTDM_ACTIVE=active" in system_text else "PARTIAL")
            )
            self.results["system_info"] = {
                line.split("=", 1)[0]: line.split("=", 1)[1]
                for line in system_text.splitlines()
                if line.startswith("KACS_") and "=" in line
            }

            self.shoot("01-desktop-panel")

            env_text = self.serial_block("GUIENV", [GUI_ENV_COMMAND], timeout=20.0)
            (self.run_dir / "gui-env.txt").write_text(env_text, encoding="utf-8")
            self.summary.append(
                "gui_environment_captured: "
                + ("OK" if "export DISPLAY=" in env_text else "FAIL")
            )
            self.results["gui_environment_captured"] = "export DISPLAY=" in env_text
            if "export DISPLAY=" not in env_text:
                return 1

            runtime_text = self.serial_block(
                "RUNTIME_DESKTOP", RUNTIME_DESKTOP_COMMANDS, timeout=90.0
            )
            (self.run_dir / "desktop-runtime-info.txt").write_text(
                runtime_text, encoding="utf-8"
            )
            self.results["runtime_desktop_info"] = {
                line.split("=", 1)[0]: line.split("=", 1)[1]
                for line in runtime_text.splitlines()
                if line.startswith("KACS_") and "=" in line
            }

            # Application menu (Whisker menu).
            self.run_gui("xfce4-popup-whiskermenu", wait=2.0)
            self.shoot("02-application-menu")
            self.vm.monitor.cmd("sendkey esc")
            time.sleep(1.0)

            # File manager (process comm is "Thunar").
            self.run_gui("thunar", "Thunar", wait=5.0)
            self.shoot("03-file-manager")
            self.kill_gui("Thunar")

            # Terminal.
            self.run_gui("qterminal", "qterminal", wait=5.0)
            self.shoot("04-terminal")
            self.kill_gui("qterminal")

            # Network controls (comm is truncated to 15 chars on Linux).
            self.run_gui("nm-connection-editor", "nm-connection-e", wait=5.0)
            self.shoot("05-network-controls")
            self.kill_gui("nm-connection-editor")

            # System settings (comm is truncated to 15 chars on Linux).
            self.run_gui("xfce4-settings-manager", "xfce4-settings-", wait=5.0)
            self.shoot("06-system-settings")
            self.kill_gui("xfce4-settings-manager")

            # Notification.
            self.serial_block(
                "NOTIFY",
                [
                    ". /tmp/kacs_gui_env; notify-send -a 'KACS OS' "
                    "'KACS desktop test' 'XFCE notifications are working.'"
                ],
                timeout=15.0,
            )
            time.sleep(2.0)
            self.shoot("07-notification")

            # Log out to show the LightDM graphical login screen.
            self.serial_block(
                "LOGOUT",
                [". /tmp/kacs_gui_env; xfce4-session-logout --logout >/tmp/kacs-logout.log 2>&1 & echo KACS_LOGOUT_REQUESTED=1"],
                timeout=15.0,
            )
            greeter_deadline = time.time() + 60.0
            greeter_seen = False
            while time.time() < greeter_deadline:
                out = self.serial_block(
                    "GREETER",
                    [
                        "echo KACS_GREETER=$(pgrep -f lightdm-gtk-greeter | head -1)",
                        "echo KACS_SESSION_PID=$(pgrep -u kali -x xfce4-session | head -1)",
                    ],
                    timeout=15.0,
                )
                if re.search(r"KACS_GREETER=\d+", out) and not re.search(
                    r"KACS_SESSION_PID=\d+", out
                ):
                    greeter_seen = True
                    break
                time.sleep(2.0)
            self.summary.append(f"graphical_login_screen: {'OK' if greeter_seen else 'FAIL'}")
            self.results["graphical_login_screen"] = greeter_seen
            time.sleep(2.0)
            self.shoot("08-login-screen")

            # Try to log back in through the greeter with the documented live
            # password (kali). The screenshot and serial check decide the result.
            if greeter_seen:
                # LightDM greeter shows username and password fields. Fill the
                # username, move to the password field, then submit.
                for key in ("k", "a", "l", "i", "tab", "k", "a", "l", "i", "ret"):
                    self.vm.monitor.cmd(f"sendkey {key}")
                    time.sleep(0.25)
                login_deadline = time.time() + 45.0
                relogin = False
                while time.time() < login_deadline:
                    out = self.serial_block(
                        "RELOGIN",
                        ["echo KACS_SESSION_PID=$(pgrep -u kali -x xfce4-session | head -1)"],
                        timeout=15.0,
                    )
                    if re.search(r"KACS_SESSION_PID=\d+", out):
                        relogin = True
                        break
                    time.sleep(2.0)
                self.summary.append(f"graphical_relogin: {'OK' if relogin else 'NOT VERIFIED'}")
                self.results["graphical_relogin"] = relogin
                if relogin:
                    # Allow xfdesktop to draw the wallpaper after the new session starts.
                    time.sleep(10.0)
                    self.shoot("09-relogin-desktop")

                    # Lock-screen appearance check (KACS-Dark theme). Unlock with the
                    # documented live password; this does not gate the main result.
                    self.serial_block(
                        "LOCK",
                        [
                            ". /tmp/kacs_gui_env; xflock4 >/tmp/kacs-lock.log 2>&1 & "
                            "echo KACS_LOCK_REQUESTED=1"
                        ],
                        timeout=15.0,
                    )
                    time.sleep(4.0)
                    self.shoot("10-lock-screen")
                    self.serial_block(
                        "UNLOCK",
                        [
                            ". /tmp/kacs_gui_env; xdotool type --delay 80 kali; "
                            "xdotool key Return; echo KACS_UNLOCK_SENT=1"
                        ],
                        timeout=15.0,
                    )
                    time.sleep(4.0)
                    lock_out = self.serial_block(
                        "LOCKCHECK",
                        [
                            ". /tmp/kacs_gui_env; echo KACS_SCREENSAVER_QUERY="
                            "$(xfce4-screensaver-command --query 2>&1 | tr '\\n' ' ')"
                        ],
                        timeout=15.0,
                    )
                    self.results["lock_screen_check"] = lock_out
                    self.shoot("11-unlocked-desktop")

            # Shutdown through ACPI/poweroff.
            before = self.vm.serial.offset()
            sudo_command(self.vm.serial, "poweroff", wait_after=0.5)
            rc = self.vm.wait_exit(90.0)
            self.summary.append(
                f"shutdown_qemu_exit: {'OK' if rc is not None else 'TIMEOUT'}"
                + (f" (rc={rc})" if rc is not None else "")
            )
            self.results["shutdown_qemu_exit"] = rc is not None
            self.ok = session_up and greeter_seen
        finally:
            tail = self.vm.serial.text()[-4000:] if self.vm.serial is not None else ""
            self.vm.stop()
            (self.run_dir / "serial-tail.txt").write_text(tail, encoding="utf-8")

        self.summary.append(f"ok: {'YES' if self.ok else 'NO'}")
        (self.run_dir / "summary.txt").write_text("\n".join(self.summary) + "\n", encoding="utf-8")
        (self.run_dir / "results.json").write_text(
            json.dumps(self.results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print("\n".join(self.summary))
        return 0 if self.ok else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iso", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--name", default="vm-desktop-uefi")
    parser.add_argument("--firmware", choices=["uefi", "bios"], default="uefi")
    parser.add_argument("--boot-timeout", type=float, default=360.0)
    parser.add_argument("--desktop-timeout", type=float, default=150.0)
    args = parser.parse_args()

    run_dir = args.out_dir / args.name
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    return DesktopTest(args, run_dir).run()


if __name__ == "__main__":
    raise SystemExit(main())
