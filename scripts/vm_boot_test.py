#!/usr/bin/env python3
"""KACS OS STEP 02 QEMU boot test harness.

Runs inside the Linux build/test environment (WSL2 Kali, KVM available).
Tests the built ISO through real UEFI (OVMF) or BIOS boot, captures GRUB
screenshots, serial-console evidence, login, diagnostics, reboot and shutdown.

This is a test harness only; it does not modify the ISO or original assets.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

OVMF_CODE = Path("/usr/share/OVMF/OVMF_CODE_4M.fd")
OVMF_VARS = Path("/usr/share/OVMF/OVMF_VARS_4M.fd")


class SerialConsole:
    def __init__(self, sock_path: Path, log_path: Path):
        self.sock_path = sock_path
        self.log_path = log_path
        self.buf = bytearray()
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.sock: socket.socket | None = None
        self.thread: threading.Thread | None = None

    def connect(self, timeout: float = 15.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.sock_path.exists():
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.connect(str(self.sock_path))
                    self.sock = s
                    break
                except OSError:
                    pass
            time.sleep(0.1)
        if self.sock is None:
            raise RuntimeError(f"Could not connect to serial socket {self.sock_path}")
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self) -> None:
        assert self.sock is not None
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("ab") as log:
            while not self.stop.is_set():
                try:
                    data = self.sock.recv(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not data:
                    break
                with self.lock:
                    self.buf.extend(data)
                log.write(data)
                log.flush()

    def text(self) -> str:
        with self.lock:
            return self.buf.decode("utf-8", errors="replace")

    def offset(self) -> int:
        with self.lock:
            return len(self.buf)

    def wait_for(self, pattern: str, timeout: float, start: int = 0) -> re.Match[str] | None:
        regex = re.compile(pattern, re.MULTILINE)
        deadline = time.time() + timeout
        while time.time() < deadline:
            text = self.text()[start:]
            match = regex.search(text)
            if match:
                return match
            time.sleep(0.25)
        return None

    def send(self, text: str) -> None:
        assert self.sock is not None
        self.sock.sendall(text.encode())

    def send_line(self, text: str) -> None:
        self.send(text + "\n")

    def close(self) -> None:
        self.stop.set()
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass


class Monitor:
    def __init__(self, sock_path: Path, timeout: float = 15.0):
        self.sock_path = sock_path
        self.lock = threading.Lock()
        deadline = time.time() + timeout
        self.sock: socket.socket | None = None
        while time.time() < deadline:
            if self.sock_path.exists():
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.connect(str(self.sock_path))
                    s.settimeout(1.0)
                    self.sock = s
                    break
                except OSError:
                    pass
            time.sleep(0.1)
        if self.sock is None:
            raise RuntimeError(f"Could not connect to QEMU monitor {self.sock_path}")
        time.sleep(0.3)
        self._drain()

    def _drain(self) -> str:
        assert self.sock is not None
        data = b""
        try:
            while True:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break
                data += chunk
        except socket.timeout:
            pass
        except OSError:
            pass
        return data.decode("utf-8", errors="replace")

    def cmd(self, command: str) -> str:
        with self.lock:
            assert self.sock is not None
            self._drain()
            self.sock.sendall((command + "\n").encode())
            time.sleep(0.15)
            return self._drain()

    def screendump(self, ppm_path: Path) -> None:
        if ppm_path.exists():
            ppm_path.unlink()
        self.cmd(f"screendump {ppm_path}")
        deadline = time.time() + 5.0
        while time.time() < deadline:
            if ppm_path.exists() and ppm_path.stat().st_size > 0:
                return
            time.sleep(0.1)
        raise RuntimeError(f"screendump did not create {ppm_path}")

    def close(self) -> None:
        with self.lock:
            if self.sock is not None:
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None


class VmRun:
    def __init__(self, args: argparse.Namespace, run_dir: Path):
        self.args = args
        self.run_dir = run_dir
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.serial_sock = run_dir / "serial.sock"
        self.monitor_sock = run_dir / "monitor.sock"
        self.serial_log = run_dir / "serial.log"
        self.proc: subprocess.Popen[bytes] | None = None
        self.serial: SerialConsole | None = None
        self.monitor: Monitor | None = None
        self._shots_done = threading.Event()

    def build_command(self) -> list[str]:
        cmd = [
            "qemu-system-x86_64",
            "-enable-kvm",
            "-cpu",
            "host",
            "-m",
            "3072",
            "-smp",
            "2",
            "-display",
            "none",
            "-vga",
            "std",
        ]
        if self.args.firmware == "uefi":
            vars_copy = self.run_dir / "OVMF_VARS_4M.fd"
            shutil.copyfile(OVMF_VARS, vars_copy)
            cmd += [
                "-drive",
                f"if=pflash,format=raw,unit=0,readonly=on,file={OVMF_CODE}",
                "-drive",
                f"if=pflash,format=raw,unit=1,file={vars_copy}",
            ]
        cmd += [
            "-cdrom",
            str(self.args.iso),
            "-boot",
            "d",
            "-netdev",
            "user,id=n0",
            "-device",
            "e1000,netdev=n0",
            "-serial",
            f"unix:{self.serial_sock},server=on,wait=off",
            "-monitor",
            f"unix:{self.monitor_sock},server=on,wait=off",
        ]
        return cmd

    def start(self) -> None:
        for p in (self.serial_sock, self.monitor_sock, self.serial_log):
            if p.exists():
                p.unlink()
        cmd = self.build_command()
        (self.run_dir / "qemu-command.txt").write_text(" ".join(cmd) + "\n", encoding="utf-8")
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=(self.run_dir / "qemu-stderr.log").open("wb"),
        )
        self.serial = SerialConsole(self.serial_sock, self.serial_log)
        self.serial.connect()
        self.monitor = Monitor(self.monitor_sock)

    def start_screenshot_thread(self) -> threading.Thread:
        def worker() -> None:
            assert self.monitor is not None
            # Sequence of screenshot times (seconds after QEMU start).
            times = [6, 8, 10, 12, 14, 16, 18, 20, 23, 26]
            t0 = time.time()
            for idx, target in enumerate(times, start=1):
                while time.time() - t0 < target:
                    if self.proc is not None and self.proc.poll() is not None:
                        return
                    time.sleep(0.2)
                ppm = self.run_dir / f"screen-{idx:02d}-t{target:02d}s.ppm"
                try:
                    self.monitor.screendump(ppm)
                    png = ppm.with_suffix(".png")
                    subprocess.run(
                        ["convert", str(ppm), str(png)],
                        check=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    if png.exists():
                        ppm.unlink()
                except Exception as exc:  # keep boot test running
                    (self.run_dir / "screenshot-errors.txt").open("a", encoding="utf-8").write(
                        f"{target}s: {exc}\n"
                    )
            self._shots_done.set()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        return thread

    def wait_exit(self, timeout: float) -> int | None:
        if self.proc is None:
            return None
        try:
            return self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def stop(self) -> None:
        if self.serial is not None:
            self.serial.close()
        if self.monitor is not None:
            self.monitor.close()
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)


def login(serial: SerialConsole, prompt_timeout: float = 240.0, start: int = 0) -> bool:
    m = serial.wait_for(r"kacs login:|login:", prompt_timeout, start=start)
    if m is None:
        return False
    pos = start + m.end()
    time.sleep(0.5)
    serial.send_line("kali")
    m2 = serial.wait_for(r"Password:", 15.0, start=pos)
    if m2 is None:
        return False
    pos = pos + m2.end()
    time.sleep(0.3)
    serial.send_line("kali")
    m3 = serial.wait_for(r"kali@kacs:[^\n]*[#$] ", 25.0, start=pos)
    if m3 is None:
        return False
    time.sleep(0.5)
    serial.send_line("stty -echo")
    time.sleep(0.5)
    return True


def run_command_block(serial: SerialConsole, marker: str, commands: list[str], timeout: float) -> str:
    begin = f"__KACS_{marker}_BEGIN__"
    end = f"__KACS_{marker}_END__"
    start = serial.offset()
    serial.send_line(f"echo {begin}; " + "; ".join(commands) + f"; echo {end}")
    if serial.wait_for(re.escape(end), timeout, start=start) is None:
        return serial.text()[start:]
    text = serial.text()[start:]
    # Echo is off, so output normally starts at the printed BEGIN marker.
    m = re.search(re.escape(begin) + r"\r?\n(.*?)" + re.escape(end), text, re.DOTALL)
    return (m.group(1) if m else text).replace("\r", "")


def sudo_command(serial: SerialConsole, command: str, wait_after: float = 0.0) -> None:
    start = serial.offset()
    serial.send_line(f"sudo {command}")
    time.sleep(1.5)
    # If sudo asks for a password, send the standard Kali live password.
    if re.search(r"\[sudo\] password for kali:|Password:", serial.text()[start:]):
        serial.send_line("kali")
    if wait_after:
        time.sleep(wait_after)


DIAGNOSTIC_COMMANDS = [
    "echo KACS_HOSTNAME=$(hostname)",
    "echo KACS_USER=$(id -un) UID=$(id -u) TTY=$(tty)",
    "echo KACS_KERNEL=$(uname -r)",
    "echo KACS_CMDLINE=$(cat /proc/cmdline)",
    "echo KACS_PID1=$(ps -p 1 -o comm=)",
    "echo KACS_SYSTEM_STATE=$(systemctl is-system-running 2>&1)",
    "echo KACS_FAILED_UNITS=$(systemctl --failed --no-legend 2>/dev/null | wc -l)",
    "echo KACS_ROOT_MOUNT=$(findmnt -n -o FSTYPE,SOURCE / | tr ' ' ':')",
    "echo KACS_LIVE_MEDIUM=$(findmnt -n -o FSTYPE,SOURCE /run/live/medium 2>/dev/null | tr ' ' ':')",
    "echo KACS_KACS_RELEASE=$(grep -c KACS /etc/kacs-release 2>/dev/null)",
    "echo KACS_ISSUE=$(head -1 /etc/issue)",
    "echo KACS_OS_PRETTY=$(grep '^PRETTY_NAME=' /etc/os-release | cut -d= -f2-)",
    "echo KACS_BLOCK_DEVICES=$(lsblk -dn -o NAME,TYPE,FSTYPE,LABEL 2>/dev/null | tr '\\n' '|')",
    "echo KACS_LINK=$(ip -br link 2>/dev/null | tr '\\n' '|')",
    "echo KACS_ADDR=$(ip -br addr 2>/dev/null | tr '\\n' '|')",
    "echo KACS_NM_ACTIVE=$(systemctl is-active NetworkManager 2>&1)",
    "echo KACS_NM=$(nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device 2>/dev/null | tr '\\n' '|')",
    "echo KACS_ROUTE=$(ip route 2>/dev/null | tr '\\n' '|')",
    "echo KACS_DNS=$(resolvectl status 2>/dev/null | grep -m1 'DNS Servers:' | sed 's/^[[:space:]]*//')",
    "echo KACS_PLYMOUTH_THEME=$(grep -E '^Theme=' /etc/plymouth/plymouthd.conf 2>/dev/null)",
    "echo KACS_PLYMOUTH_FILE=$(test -f /usr/share/plymouth/themes/kacs/bootpage.png && echo yes || echo no)",
    "echo KACS_GRUB_BG=$(ls -l /run/live/medium/live/* 2>/dev/null | wc -l)",
    "if ping -c 1 -W 3 10.0.2.2 >/dev/null 2>&1; then echo KACS_PING_GATEWAY=OK; else echo KACS_PING_GATEWAY=FAIL; fi",
    "if getent hosts deb.debian.org >/dev/null 2>&1; then echo KACS_DNS_RESOLVE=OK; else echo KACS_DNS_RESOLVE=FAIL; fi",
    "if curl -s -m 8 -o /dev/null http://deb.debian.org/; then echo KACS_HTTP=OK; else echo KACS_HTTP=FAIL; fi",
]

FAILSAFE_COMMANDS = [
    "echo KACS_HOSTNAME=$(hostname)",
    "echo KACS_KERNEL=$(uname -r)",
    "echo KACS_CMDLINE=$(cat /proc/cmdline)",
    "echo KACS_PID1=$(ps -p 1 -o comm=)",
    "echo KACS_SYSTEM_STATE=$(systemctl is-system-running 2>&1)",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iso", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--firmware", choices=["uefi", "bios"], default="uefi")
    parser.add_argument("--scenario", choices=["live", "failsafe"], default="live")
    parser.add_argument("--grub-key-delay", type=float, default=0.0)
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--skip-reboot", action="store_true")
    args = parser.parse_args()

    run_dir = args.out_dir / args.name
    if run_dir.exists():
        shutil.rmtree(run_dir)
    vm = VmRun(args, run_dir)
    summary_lines: list[str] = []
    ok = False
    try:
        vm.start()
        summary_lines.append(f"name: {args.name}")
        summary_lines.append(f"firmware: {args.firmware}")
        summary_lines.append(f"scenario: {args.scenario}")
        summary_lines.append(f"iso: {args.iso}")
        if args.screenshots:
            vm.start_screenshot_thread()

        if args.scenario == "failsafe":
            # Wait until the GRUB menu is expected, then select:
            # Advanced -> first entry (failsafe/diagnostic mode).
            assert vm.monitor is not None
            time.sleep(args.grub_key_delay)
            vm.monitor.cmd("sendkey down")
            time.sleep(0.4)
            vm.monitor.cmd("sendkey ret")
            time.sleep(0.6)
            vm.monitor.cmd("sendkey ret")
            time.sleep(0.5)

        assert vm.serial is not None
        logged_in = login(vm.serial, prompt_timeout=300.0)
        summary_lines.append(f"login: {'OK' if logged_in else 'FAIL'}")

        diag_text = ""
        if logged_in:
            if args.scenario == "live":
                diag_text = run_command_block(vm.serial, "DIAG", DIAGNOSTIC_COMMANDS, timeout=90.0)
                (run_dir / "diagnostics.txt").write_text(diag_text, encoding="utf-8")
                summary_lines.append(
                    "diagnostics_captured: "
                    + ("OK" if "KACS_KERNEL=" in diag_text and "KACS_SYSTEM_STATE=" in diag_text else "PARTIAL")
                )
            else:
                diag_text = run_command_block(vm.serial, "FAILSAFE", FAILSAFE_COMMANDS, timeout=60.0)
                (run_dir / "failsafe-diagnostics.txt").write_text(diag_text, encoding="utf-8")
                summary_lines.append(
                    "failsafe_diagnostics_captured: "
                    + ("OK" if "KACS_CMDLINE=" in diag_text else "PARTIAL")
                )

            reboot_ok = False
            if not args.skip_reboot:
                before_reboot = vm.serial.offset()
                sudo_command(vm.serial, "reboot", wait_after=1.0)
                # Wait for shutdown messages and a fresh login prompt after reset.
                prompt = vm.serial.wait_for(r"kacs login:|login:", 180.0, start=before_reboot)
                summary_lines.append(f"reboot_to_login_prompt: {'OK' if prompt else 'FAIL'}")
                if prompt:
                    if login(vm.serial, prompt_timeout=15.0, start=before_reboot + prompt.start()):
                        reboot_ok = True
                        probe = run_command_block(
                            vm.serial,
                            "AFTER_REBOOT",
                            [
                                "echo KACS_REBOOT_UPTIME=$(cut -d' ' -f1 /proc/uptime)",
                                "echo KACS_REBOOT_KERNEL=$(uname -r)",
                            ],
                            timeout=30.0,
                        )
                        (run_dir / "after-reboot.txt").write_text(probe, encoding="utf-8")
                        summary_lines.append("re-login_after_reboot: OK")
                    else:
                        summary_lines.append("re-login_after_reboot: FAIL")

            # Shutdown and verify QEMU exits by itself (ACPI/poweroff).
            if vm.proc is not None and vm.proc.poll() is None:
                sudo_command(vm.serial, "poweroff", wait_after=0.5)
                rc = vm.wait_exit(90.0)
                summary_lines.append(
                    f"shutdown_qemu_exit: {'OK' if rc is not None else 'TIMEOUT'}"
                    + (f" (rc={rc})" if rc is not None else "")
                )
                ok = rc is not None and logged_in
            else:
                summary_lines.append("shutdown_qemu_exit: ALREADY_EXITED")
                ok = logged_in
        else:
            summary_lines.append("login_failed: serial console did not reach a shell")
    finally:
        tail = ""
        if vm.serial is not None:
            tail = vm.serial.text()[-4000:]
        vm.stop()
        (run_dir / "serial-tail.txt").write_text(tail, encoding="utf-8")

    summary_lines.append(f"ok: {'YES' if ok else 'NO'}")
    (run_dir / "summary.txt").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    print("\n".join(summary_lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
