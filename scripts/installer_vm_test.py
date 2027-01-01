#!/usr/bin/env python3
"""KACS OS STEP 04 installer virtual-machine test harness.

Runs inside the Linux build/test environment (WSL2 Kali with QEMU/KVM and
OVMF).  It boots the built KACS ISO and exercises the installer against
virtual disks only (raw image files); it never touches host block devices.

Scenarios:
  live           Boot the default live entry, verify installer presence and
                 that kacs-installer.service is NOT started, list disks.
  install-entry  Select the "Install KACS OS" boot-menu entry, verify
                 kacs.installer=1, the service, Xorg and the GTK wizard
                 process, capture a screenshot of the wizard.
  install        Boot the live entry with a target virtual disk attached, plan
                 (erase/dual boot) via the installer library, run the CLI
                 engine with the exact confirmation phrase, capture evidence.
  first-boot     Boot the installed target disk (no ISO) and log in as the
                 created user to verify first boot and bootloader config.

This harness is test-only; it does not modify the ISO or original assets.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from vm_boot_test import Monitor, SerialConsole, run_command_block

OVMF_CODE = Path("/usr/share/OVMF/OVMF_CODE_4M.fd")
OVMF_VARS = Path("/usr/share/OVMF/OVMF_VARS_4M.fd")

PLAN_SCRIPT = r'''#!/usr/bin/env python3
"""Plan an installation for the VM harness and write /tmp/kacs-config.json."""
import json
import sys
from kacs_installer.command_runner import CommandRunner
from kacs_installer.install_log import InstallLogger
from kacs_installer.discovery import Discovery
from kacs_installer.planning import LayoutOptions, plan_dual_boot, plan_erase_disk
from kacs_installer.model import InstallConfig, InstallationMode
from kacs_installer.validation import validate_config

target, mode, username, fullname, hostname, timezone = sys.argv[1:7]
logger = InstallLogger(None)
runner = CommandRunner(logger)
disc = Discovery(runner, logger, include_os=True, os_prober=True).discover()
disk = next((d for d in disc.disks if d.path == target), None)
if disk is None:
    print("TARGET_NOT_FOUND", target)
    print("DISKS=" + ",".join(d.path for d in disc.disks))
    raise SystemExit(2)
if mode == "erase":
    plan = plan_erase_disk(disk, firmware=disc.firmware, os_result=disc.os_detection)
elif mode == "dualboot":
    plan = plan_dual_boot(disk, firmware=disc.firmware, os_result=disc.os_detection)
else:
    raise SystemExit("unknown mode " + mode)
config = InstallConfig(
    mode=plan.mode,
    disk_path=disk.path,
    plan=plan,
    firmware=disc.firmware,
    username=username,
    full_name=fullname,
    hostname=hostname,
    timezone=timezone,
    password="ValidationOnly1!",
)
validate_config(config)
with open("/tmp/kacs-config.json", "w", encoding="utf-8") as handle:
    json.dump(config.public_dict(), handle, indent=2, sort_keys=True)
print("PLAN_OK mode=%s disk=%s firmware=%s kind=%s ptable=%s" % (
    plan.mode.value, disk.path, disc.firmware.value, disk.kind.value, disk.ptype))
for o in disc.os_detection.oses:
    print("DETECTED_OS %s | %s | %s | %s" % (o.kind, o.name, o.partition_path or o.disk_path, o.evidence))
for e in plan.entries:
    print("PLAN_ENTRY role=%s action=%s path=%s start=%s size=%s fs=%s mount=%s" % (
        e.role.value, e.action.value, e.path or "(new)", e.start_bytes, e.size_bytes, e.filesystem, e.mountpoint))
print("LIVE_SOURCE disk=%s medium=%s" % (disc.live_source.disk_path, disc.live_source.medium_mount))
'''

VERIFY_LIVE_DISK_SCRIPT = r'''#!/bin/bash
echo "=== disk layout ==="
lsblk -o NAME,MAJ:MIN,SIZE,TYPE,FSTYPE,LABEL,PARTLABEL,MOUNTPOINT /dev/* 2>/dev/null | grep -v loop || true
echo "=== blkid ==="
blkid 2>/dev/null || true
echo "=== parted ==="
parted -s "$1" unit B print 2>&1 || true
'''

LIST_DISK_SCRIPT = r'''#!/bin/bash
TARGET="$1"
echo "=== lsblk ==="
lsblk -b -o NAME,SIZE,TYPE,FSTYPE,LABEL,PARTUUID,UUID,MOUNTPOINT
echo "=== target partition table (before/after) ==="
parted -s "$TARGET" unit B print 2>&1 || true
'''

INSTALL_RUN_SCRIPT = r'''#!/bin/bash
set -u
CONFIG=/tmp/kacs-config.json
PHRASE_FILE=/tmp/kacs-phrase.txt
PASSWORD_FILE=/tmp/kacs-password.txt
PHRASE="$(cat "$PHRASE_FILE")"
echo "=== running installer ==="
cat "$PASSWORD_FILE" | kacs-installer --execute-config "$CONFIG" --confirm "$PHRASE" --password-stdin
rc=$?
echo "KACS_INSTALL_RC=$rc"
echo "=== installer log tail ==="
tail -n 80 /var/log/kacs-installer.log 2>/dev/null || true
exit $rc
'''

INSTALLED_VERIFY_SCRIPT = r'''#!/bin/bash
echo "=== identity ==="
echo "KACS_HOSTNAME=$(hostname)"
echo "KACS_USER=$(id)"
echo "KACS_GROUPS=$(groups)"
echo "KACS_KERNEL=$(uname -r)"
echo "KACS_OS_RELEASE=$(grep -E '^(NAME|PRETTY_NAME)=' /etc/os-release | tr '\n' ' ')"
echo "KACS_RELEASE_FILE=$(grep -E '^KACS_OS_(STEP|VERSION|INSTALLED)' /etc/kacs-release 2>/dev/null | tr '\n' '|')"
echo "KACS_ISSUE=$(head -1 /etc/issue 2>/dev/null)"
echo "KACS_UPTIME=$(cut -d' ' -f1 /proc/uptime)"
echo "KACS_SYSTEM_STATE=$(systemctl is-system-running 2>&1)"
echo "KACS_FAILED_UNITS=$(systemctl --failed --no-legend 2>/dev/null | wc -l)"
echo "=== storage ==="
findmnt -no SOURCE,FSTYPE,OPTIONS / /boot/efi /home 2>/dev/null || true
echo "FSTAB:"
grep -v '^#' /etc/fstab | sed '/^$/d'
echo "DF_ROOT=$(df -h / | tail -1)"
echo "=== system config ==="
echo "TIMEZONE=$(cat /etc/timezone 2>/dev/null) $(date +%Z)"
echo "KEYBOARD=$(grep -E '^XKBLAYOUT=' /etc/default/keyboard 2>/dev/null)"
echo "LOCALE=$(grep -E '^LANG=' /etc/default/locale 2>/dev/null)"
echo "=== bootloader ==="
ls -l /boot/vmlinuz-* /boot/initrd.img-* 2>/dev/null | head -4
ls -l /boot/efi/EFI/KACS/ 2>/dev/null || echo "NO_EFI_KACS"
ls -l /boot/grub/kacs-theme/ 2>/dev/null | head -3 || echo "NO_GRUB_THEME"
echo "GRUB_DEFAULTS:"
grep -E '^GRUB_(CMDLINE|DEFAULT|DISTRIBUTOR|THEME|DISABLE)' /etc/default/grub 2>/dev/null
echo "GRUB_CFG_MENUENTRIES:"
grep -E '^[[:space:]]*menuentry ' /boot/grub/grub.cfg 2>/dev/null | head -20
echo "GRUB_CFG_KACS:"
grep -n 'KACS_ROOT\|kacs-theme\|linux.*root=' /boot/grub/grub.cfg 2>/dev/null | head -8
if command -v efibootmgr >/dev/null 2>&1; then
  echo "EFIBOOTMGR:"
  efibootmgr -v 2>&1 | head -12
fi
echo "=== live user removed? ==="
if id kali >/dev/null 2>&1; then echo "KALI_LIVE_USER_PRESENT=yes"; else echo "KALI_LIVE_USER_PRESENT=no"; fi
echo "=== home ==="
ls -la /home 2>/dev/null
echo "=== done ==="
'''

DIAG_COMMANDS = [
    "echo KACS_INSTALLER_VERSION=$(kacs-installer --version 2>&1)",
    "echo KACS_RELEASE_FILE=$(grep -E 'KACS_OS_(STEP|NAME)' /etc/kacs-release 2>/dev/null | tr '\\n' '|')",
    "echo KACS_CMDLINE=$(cat /proc/cmdline)",
    "echo KACS_SERVICE_ENABLED=$(systemctl is-enabled kacs-installer 2>&1)",
    "echo KACS_SERVICE_ACTIVE=$(systemctl is-active kacs-installer 2>&1)",
    "echo KACS_SERVICE_CONDITION=$(systemctl show -p ConditionResult -p ActiveState kacs-installer 2>&1 | tr '\\n' ' ')",
    "echo KACS_BINS=$(ls -l /usr/local/bin/kacs-installer* 2>&1 | awk '{print $1\":\"$NF}' | tr '\\n' '|')",
    "echo KACS_PYMOD=$(python3 -c 'import kacs_installer; print(kacs_installer.__version__)' 2>&1)",
    "echo KACS_GTK=$(python3 -c 'import gi; gi.require_version(\"Gtk\",\"3.0\"); from gi.repository import Gtk; print(str(Gtk.get_major_version())+\".\"+str(Gtk.get_minor_version()))' 2>&1)",
    "echo KACS_XORG=$(command -v Xorg) KACS_XINIT=$(command -v xinit)",
    "echo KACS_THEME=$(test -f /usr/share/kacs/grub/theme.txt && echo yes || echo no) ICON=$(test -f /usr/share/kacs/assets/icon.png && echo yes || echo no)",
    "echo KACS_PKGS=$(dpkg-query -W -f='${Package}=${Version} ' python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-pango-1.0 grub-common grub2-common grub-efi-amd64-bin grub-pc-bin os-prober efibootmgr squashfs-tools rsync mtools xserver-xorg-core xserver-xorg-legacy xinit 2>&1)",
    "echo KACS_LIVE_SOURCE=$(findmnt -n -o SOURCE /run/live/medium 2>/dev/null)",
    "echo KACS_DISKS=$(lsblk -dn -o NAME,SIZE,TYPE,TRAN 2>/dev/null | tr '\\n' '|')",
    "echo KACS_ISSUE=$(head -1 /etc/issue)",
]


def _token() -> str:
    return uuid.uuid4().hex[:10]


def wait_for(serial: SerialConsole, pattern: str, timeout: float, start: int = 0):
    return serial.wait_for(pattern, timeout, start=start)


def upload_text(serial: SerialConsole, remote_path: str, text: str, timeout: float = 90.0) -> bool:
    """Upload a text file over the serial console using base64 in small chunks."""
    encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
    tmp = remote_path + ".b64"
    serial.send_line(f"rm -f {tmp} {remote_path}")
    time.sleep(0.2)
    for index in range(0, len(encoded), 400):
        chunk = encoded[index:index + 400]
        serial.send_line(f"printf '%s' '{chunk}' >> {tmp}")
        time.sleep(0.055)
    marker = "UPLOAD_OK_" + _token()
    start = serial.offset()
    serial.send_line(
        f"base64 -d {tmp} > {remote_path} && chmod 0755 {remote_path} && rm -f {tmp} && echo {marker}"
    )
    return wait_for(serial, re.escape(marker), timeout, start=start) is not None


def run_sudo_script(
    serial: SerialConsole,
    script_path: str,
    password: str,
    timeout: float,
    args: str = "",
) -> tuple[int | None, str]:
    """Run `sudo -S bash <script_path> [args]` and return (rc, output)."""
    marker = "KACS_SCRIPT_DONE_" + _token()
    start = serial.offset()
    serial.send_line(f"sudo -S bash {script_path} {args}; echo {marker} rc=$?")
    prompt = wait_for(serial, r"\[sudo\] password for [^:\r\n]+:", 8.0, start=start)
    if prompt is not None:
        serial.send_line(password)
    match = wait_for(serial, re.escape(marker) + r" rc=(\d+)", timeout, start=start)
    text = serial.text()[start:]
    if match is None:
        return None, text
    rc = int(match.group(1))
    body = text[: match.start()]
    # Drop the echoed command line / sudo prompt noise.
    body = re.sub(r"^.*sudo -S bash .*\r?\n", "", body, count=1, flags=re.DOTALL)
    body = re.sub(r"\[sudo\] password for kali: ?\r?\n?", "", body)
    return rc, body.replace("\r", "")


def login_as(
    serial: SerialConsole,
    username: str,
    password: str,
    prompt_timeout: float = 300.0,
    start: int = 0,
) -> bool:
    m = wait_for(serial, r"(?:kacs|kacs-[a-z0-9-]+|[a-z0-9-]+) login:", prompt_timeout, start=start)
    if m is None:
        return False
    pos = start + m.end()
    time.sleep(0.5)
    serial.send_line(username)
    m2 = wait_for(serial, r"Password:", 15.0, start=pos)
    if m2 is None:
        return False
    pos = pos + m2.end()
    time.sleep(0.3)
    serial.send_line(password)
    prompt = re.escape(username) + r"@[A-Za-z0-9-]+:[^\n]*[#$] "
    m3 = wait_for(serial, prompt, 40.0, start=pos)
    if m3 is None:
        return False
    time.sleep(0.5)
    serial.send_line("stty -echo")
    time.sleep(0.4)
    return True


class InstallerVm:
    def __init__(self, args: argparse.Namespace, run_dir: Path):
        self.args = args
        self.run_dir = run_dir
        self.serial_sock = run_dir / "serial.sock"
        self.monitor_sock = run_dir / "monitor.sock"
        self.serial_log = run_dir / "serial.log"
        self.proc: subprocess.Popen[bytes] | None = None
        self.serial: SerialConsole | None = None
        self.monitor: Monitor | None = None
        self.vars_file = run_dir / "OVMF_VARS_4M.fd"
        self.extra_args: list[str] = []

    def build_command(self) -> list[str]:
        cmd = [
            "qemu-system-x86_64",
            "-enable-kvm",
            "-cpu", "host",
            "-m", str(self.args.memory),
            "-smp", "2",
            "-display", "none",
            "-vga", "std",
        ]
        if self.args.firmware == "uefi":
            if self.args.vars and Path(self.args.vars).exists():
                shutil.copyfile(self.args.vars, self.vars_file)
            elif not self.vars_file.exists():
                shutil.copyfile(OVMF_VARS, self.vars_file)
            cmd += [
                "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={OVMF_CODE}",
                "-drive", f"if=pflash,format=raw,unit=1,file={self.vars_file}",
            ]
        for idx, (path, transport) in enumerate(self.args.disks):
            if transport == "virtio":
                cmd += ["-drive", f"file={path},format=raw,if=virtio,cache=writeback"]
            elif transport == "nvme":
                cmd += [
                    "-drive", f"file={path},format=raw,if=none,id=nvme{idx},cache=writeback",
                    "-device", f"nvme,drive=nvme{idx},serial=KACSNVME{idx}",
                ]
            elif transport == "usb":
                if not any("qemu-xhci" in a for a in cmd):
                    cmd += ["-device", "qemu-xhci,id=xhci0"]
                cmd += [
                    "-drive", f"file={path},format=raw,if=none,id=usb{idx},cache=writeback",
                    "-device", f"usb-storage,drive=usb{idx},bus=xhci0.0",
                ]
            else:
                raise SystemExit(f"Unsupported disk transport: {transport}")
        if self.args.iso and self.args.scenario != "first-boot":
            cmd += ["-cdrom", str(self.args.iso), "-boot", "order=d,menu=off"]
        else:
            cmd += ["-boot", "order=c,menu=off"]
        cmd += [
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
            "-serial", f"unix:{self.serial_sock},server=on,wait=off",
            "-monitor", f"unix:{self.monitor_sock},server=on,wait=off",
        ]
        if self.args.cpu_max:
            cmd = [c if c != "host" else "max" for c in cmd]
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
        self.serial.connect(timeout=20.0)
        self.monitor = Monitor(self.monitor_sock)

    def screenshot(self, name: str) -> Path | None:
        assert self.monitor is not None
        ppm = self.run_dir / f"{name}.ppm"
        png = self.run_dir / f"{name}.png"
        try:
            self.monitor.screendump(ppm)
            subprocess.run(
                ["convert", str(ppm), str(png)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if ppm.exists():
                ppm.unlink()
            return png if png.exists() else None
        except Exception as exc:
            (self.run_dir / "screenshot-errors.txt").open("a", encoding="utf-8").write(f"{name}: {exc}\n")
            return None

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


def scenario_live(vm: InstallerVm, args: argparse.Namespace, run_dir: Path, summary: list[str]) -> bool:
    assert vm.serial is not None
    if args.screenshots:
        time.sleep(7.0)
        vm.screenshot("01-grub-menu")
    logged_in = login_as(vm.serial, "kali", "kali", prompt_timeout=360.0)
    summary.append(f"login: {'OK' if logged_in else 'FAIL'}")
    if not logged_in:
        return False
    diag = run_command_block(vm.serial, "DIAG", DIAG_COMMANDS, timeout=120.0)
    (run_dir / "diagnostics.txt").write_text(diag, encoding="utf-8")
    # Full JSON discovery output.
    start = vm.serial.offset()
    vm.serial.send_line("echo __DISKS_BEGIN__; kacs-installer --list-disks --json; echo __DISKS_END__")
    wait_for(vm.serial, "__DISKS_END__", 60.0, start=start)
    raw = vm.serial.text()[start:]
    match = re.search(r"__DISKS_BEGIN__\r?\n(.*?)__DISKS_END__", raw, re.DOTALL)
    if match:
        (run_dir / "list-disks.json").write_text(match.group(1).replace("\r", ""), encoding="utf-8")
    ok = "KACS_INSTALLER_VERSION=" in diag and "KACS_SERVICE_ACTIVE=inactive" in diag
    summary.append(f"installer_present: {'OK' if 'KACS_INSTALLER_VERSION=' in diag else 'FAIL'}")
    summary.append(f"service_inactive_on_live_entry: {'OK' if 'KACS_SERVICE_ACTIVE=inactive' in diag else 'CHECK'}")
    # Shutdown cleanly.
    before = vm.serial.offset()
    vm.serial.send_line("sudo -S poweroff")
    if wait_for(vm.serial, r"\[sudo\] password for kali:", 5.0, start=before) is not None:
        vm.serial.send_line("kali")
    rc = vm.wait_exit(120.0)
    summary.append(f"shutdown_qemu_exit: {'OK' if rc is not None else 'TIMEOUT'}")
    return ok and rc is not None


def scenario_install_entry(vm: InstallerVm, args: argparse.Namespace, run_dir: Path, summary: list[str]) -> bool:
    assert vm.serial is not None and vm.monitor is not None
    time.sleep(args.grub_key_delay)
    vm.monitor.cmd("sendkey down")
    time.sleep(0.5)
    vm.monitor.cmd("sendkey ret")
    time.sleep(1.0)
    vm.screenshot("01-after-selection")
    logged_in = login_as(vm.serial, "kali", "kali", prompt_timeout=360.0)
    summary.append(f"login: {'OK' if logged_in else 'FAIL'}")
    if not logged_in:
        return False
    # Give the installer service / Xorg / GTK a moment to come up.
    time.sleep(max(0.0, args.gui_settle))
    vm.screenshot("02-installer-gui")
    commands = [
        "echo KACS_CMDLINE=$(cat /proc/cmdline)",
        "echo KACS_SERVICE_ACTIVE=$(systemctl is-active kacs-installer 2>&1)",
        "echo KACS_SERVICE_CONDITION=$(systemctl show -p ConditionResult -p ExecMainStatus -p SubState kacs-installer 2>&1 | tr '\\n' ' ')",
        "echo KACS_PROC=$(pgrep -af 'Xorg|kacs_installer|kacs-installer|xinit' | tr '\\n' '|')",
        "echo KACS_X11=$(ls /tmp/.X11-unix/ 2>/dev/null | tr '\\n' ' ')",
        "echo KACS_TTY1=$(systemctl is-active getty@tty1 2>&1)",
        "echo KACS_JOURNAL_START",
        "journalctl -u kacs-installer --no-pager -n 25 2>&1 | tail -25",
        "echo KACS_JOURNAL_END",
    ]
    diag = run_command_block(vm.serial, "INSTALLENTRY", commands, timeout=90.0)
    (run_dir / "install-entry-diagnostics.txt").write_text(diag, encoding="utf-8")
    cmdline_ok = "kacs.installer=1" in diag
    service_ok = "KACS_SERVICE_ACTIVE=active" in diag
    process_ok = "Xorg" in diag and "kacs_installer" in diag
    screenshot = run_dir / "02-installer-gui.png"
    summary.append(f"cmdline_kacs_installer_1: {'OK' if cmdline_ok else 'FAIL'}")
    summary.append(f"service_active: {'OK' if service_ok else 'FAIL'}")
    summary.append(f"xorg_and_gui_process: {'OK' if process_ok else 'CHECK'}")
    summary.append(f"screenshot: {'OK' if screenshot.exists() else 'MISSING'}")
    before = vm.serial.offset()
    vm.serial.send_line("sudo -S poweroff")
    if wait_for(vm.serial, r"\[sudo\] password for kali:", 5.0, start=before) is not None:
        vm.serial.send_line("kali")
    rc = vm.wait_exit(120.0)
    summary.append(f"shutdown_qemu_exit: {'OK' if rc is not None else 'TIMEOUT'}")
    return cmdline_ok and service_ok and rc is not None


def scenario_install(vm: InstallerVm, args: argparse.Namespace, run_dir: Path, summary: list[str]) -> bool:
    assert vm.serial is not None
    serial = vm.serial
    logged_in = login_as(serial, "kali", "kali", prompt_timeout=360.0)
    summary.append(f"login: {'OK' if logged_in else 'FAIL'}")
    if not logged_in:
        return False
    if not upload_text(serial, "/tmp/kacs_plan.py", PLAN_SCRIPT):
        summary.append("upload_plan_script: FAIL")
        return False
    summary.append("upload_plan_script: OK")
    # Capture partition table before any write.
    if not upload_text(serial, "/tmp/list_disks.sh", LIST_DISK_SCRIPT):
        summary.append("upload_list_script: FAIL")
        return False
    rc, before = run_sudo_script(serial, "/tmp/list_disks.sh", "kali", 60.0, args.target)
    (run_dir / "disk-before.txt").write_text(before, encoding="utf-8")
    summary.append(f"disk_layout_before_rc={rc}")
    # Build the planning config with the installer's own discovery/planning code.
    marker = "PLAN_DONE_" + _token()
    start = serial.offset()
    serial.send_line(
        f"python3 /tmp/kacs_plan.py {args.target} {args.mode} {args.user} '{args.full_name}' "
        f"{args.hostname} {args.timezone}; echo {marker} rc=$?"
    )
    match = wait_for(serial, re.escape(marker) + r" rc=(\d+)", 120.0, start=start)
    plan_text = serial.text()[start:].replace("\r", "")
    (run_dir / "plan-output.txt").write_text(plan_text, encoding="utf-8")
    if match is None or int(match.group(1)) != 0:
        summary.append("plan: FAIL")
        return False
    summary.append("plan: OK")
    # Confirmation phrase and password file (mode 600, ephemeral live overlay only).
    serial.send_line("kacs-installer --print-phrase /tmp/kacs-config.json > /tmp/kacs-phrase.txt 2>/tmp/kacs-phrase.err; echo PHRASE_DONE")
    wait_for(serial, "PHRASE_DONE", 30.0, start=serial.offset())
    serial.send_line("cat /tmp/kacs-phrase.txt")
    time.sleep(1.0)
    phrase_match = re.search(
        r"^((?:ERASE|DUAL BOOT|APPLY PLAN|INSTALL USB) \S+ [0-9a-f]{4})\s*$",
        serial.text(),
        re.MULTILINE,
    )
    if not phrase_match:
        summary.append("confirmation_phrase: FAIL")
        return False
    phrase = phrase_match.group(1)
    summary.append(f"confirmation_phrase: {phrase}")
    serial.send_line("umask 077; printf '%s\\n' 'KacsTestPass1!' > /tmp/kacs-password.txt")
    time.sleep(0.3)
    summary.append(f"install_script_upload: {'OK' if upload_text(serial, '/tmp/kacs_install_run.sh', INSTALL_RUN_SCRIPT) else 'FAIL'}")
    rc, install_output = run_sudo_script(serial, "/tmp/kacs_install_run.sh", "kali", args.install_timeout)
    (run_dir / "install-output.txt").write_text(install_output, encoding="utf-8")
    summary.append(f"install_rc={rc}")
    # Pull the final result JSON + verification table from output.
    install_ok = rc == 0 and '"success": true' in install_output
    summary.append(f"install_success: {'OK' if install_ok else 'FAIL'}")
    # Partition table after write.
    rc2, after = run_sudo_script(serial, "/tmp/list_disks.sh", "kali", 60.0, args.target)
    (run_dir / "disk-after.txt").write_text(after, encoding="utf-8")
    summary.append(f"disk_layout_after_rc={rc2}")
    # Screenshot of console after install (text console on tty1).
    vm.screenshot("after-install-console")
    before_exit = serial.offset()
    serial.send_line("sudo -S poweroff")
    if wait_for(serial, r"\[sudo\] password for kali:", 5.0, start=before_exit) is not None:
        serial.send_line("kali")
    exit_rc = vm.wait_exit(120.0)
    summary.append(f"shutdown_qemu_exit: {'OK' if exit_rc is not None else 'TIMEOUT'}")
    return install_ok and exit_rc is not None


def scenario_first_boot(vm: InstallerVm, args: argparse.Namespace, run_dir: Path, summary: list[str]) -> bool:
    assert vm.serial is not None
    serial = vm.serial
    screenshot = None
    logged_in = login_as(serial, args.user, args.install_password, prompt_timeout=300.0)
    summary.append(f"installed_login: {'OK' if logged_in else 'FAIL'}")
    if not logged_in:
        screenshot = vm.screenshot("firstboot-login-failure")
        return False
    if not upload_text(serial, "/tmp/verify_installed.sh", INSTALLED_VERIFY_SCRIPT):
        summary.append("upload_verify_script: FAIL")
        return False
    rc, verify_out = run_sudo_script(serial, "/tmp/verify_installed.sh", args.install_password, 120.0)
    (run_dir / "first-boot-diagnostics.txt").write_text(verify_out, encoding="utf-8")
    summary.append(f"verify_script_rc={rc}")
    checks = {
        "hostname": f"KACS_HOSTNAME={args.hostname}" in verify_out,
        "user_groups": args.user in verify_out and "sudo" in verify_out,
        "grub_cfg_generated": "GRUB_CFG_MENUENTRIES:" in verify_out and "KACS OS" in verify_out,
        "kacs_release_installed": 'KACS_OS_STEP="STEP 04 installed system"' in verify_out,
        "fstab_has_root": " / " in verify_out.replace("\t", " "),
        "system_state": "running" in verify_out or "degraded" in verify_out,
        "live_user_removed": "KALI_LIVE_USER_PRESENT=no" in verify_out,
        "efi_kacs_loader": "NO_EFI_KACS" not in verify_out if args.firmware == "uefi" else True,
    }
    for name, ok in checks.items():
        summary.append(f"{name}: {'OK' if ok else 'CHECK'}")
    # Save a VGA screenshot of the logged-in console before shutting down.
    vm.screenshot("first-boot-console")
    before_exit = serial.offset()
    serial.send_line(f"echo {args.install_password} | sudo -S poweroff")
    time.sleep(1.5)
    rc_exit = vm.wait_exit(120.0)
    if rc_exit is None:
        prompt = wait_for(serial, r"\[sudo\] password", 5.0, start=before_exit)
        if prompt is not None:
            serial.send_line(args.install_password)
        rc_exit = vm.wait_exit(120.0)
    summary.append(f"shutdown_qemu_exit: {'OK' if rc_exit is not None else 'TIMEOUT'}")
    return logged_in and rc is not None and rc_exit is not None and checks["hostname"] and checks["kacs_release_installed"]


def parse_disks(values: list[str] | None) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for value in values or []:
        if ":" in value and value.rsplit(":", 1)[1] in ("virtio", "nvme", "usb"):
            path, transport = value.rsplit(":", 1)
        else:
            path, transport = value, "virtio"
        result.append((path, transport))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--scenario", required=True, choices=["live", "install-entry", "install", "first-boot"])
    parser.add_argument("--firmware", choices=["uefi", "bios"], default="uefi")
    parser.add_argument("--disk", action="append", default=[], help="path[:virtio|nvme|usb]")
    parser.add_argument("--vars", type=Path, help="existing OVMF vars file to copy (for first-boot continuity)")
    parser.add_argument("--memory", type=int, default=4096)
    parser.add_argument("--cpu-max", action="store_true")
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--grub-key-delay", type=float, default=0.0)
    parser.add_argument("--gui-settle", type=float, default=20.0)
    parser.add_argument("--mode", choices=["erase", "dualboot"], default="erase")
    parser.add_argument("--target", default="/dev/vda")
    parser.add_argument("--user", default="kacstest")
    parser.add_argument("--full-name", default="KACS Test User")
    parser.add_argument("--hostname", default="kacs-test")
    parser.add_argument("--timezone", default="Europe/Berlin")
    parser.add_argument("--install-password", default="KacsTestPass1!")
    parser.add_argument("--install-timeout", type=float, default=1500.0)
    args = parser.parse_args()
    if args.scenario != "first-boot" and not args.iso:
        parser.error("--iso is required for live/install-entry/install scenarios")
    args.disks = parse_disks(args.disk)

    run_dir = args.out_dir / args.name
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    vm = InstallerVm(args, run_dir)
    summary = [
        f"name: {args.name}",
        f"scenario: {args.scenario}",
        f"firmware: {args.firmware}",
        f"iso: {args.iso}",
        f"disks: {args.disks}",
    ]
    ok = False
    try:
        vm.start()
        if args.scenario == "live":
            ok = scenario_live(vm, args, run_dir, summary)
        elif args.scenario == "install-entry":
            ok = scenario_install_entry(vm, args, run_dir, summary)
        elif args.scenario == "install":
            ok = scenario_install(vm, args, run_dir, summary)
        elif args.scenario == "first-boot":
            ok = scenario_first_boot(vm, args, run_dir, summary)
    except Exception as exc:  # keep evidence on failure
        summary.append(f"harness_error: {type(exc).__name__}: {exc}")
    finally:
        tail = ""
        if vm.serial is not None:
            tail = vm.serial.text()[-6000:]
        vm.stop()
        (run_dir / "serial-tail.txt").write_text(tail, encoding="utf-8")
        if args.firmware == "uefi" and vm.vars_file.exists():
            summary.append(f"ovmf_vars: {vm.vars_file}")
    summary.append(f"ok: {'YES' if ok else 'NO'}")
    (run_dir / "summary.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
