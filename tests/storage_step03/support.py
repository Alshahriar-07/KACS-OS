"""Shared fakes/helpers for STEP 03 storage tests (standard library only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from storage.kacs_storage.detection import StorageDetector
from storage.kacs_storage.runner import CommandResult


class FakeRunner:
    def __init__(self, handler: Callable[[list[str]], Any]):
        self.handler = handler
        self.calls: list[list[str]] = []

    def run(self, args, *, timeout: float | None = None) -> CommandResult:
        argv = [str(a) for a in args]
        self.calls.append(argv)
        result = self.handler(argv)
        if isinstance(result, CommandResult):
            return result
        if isinstance(result, tuple):
            rc, out = result[0], result[1]
            err = result[2] if len(result) > 2 else ""
            return CommandResult(args=argv, returncode=rc, stdout=out, stderr=err)
        return CommandResult(args=argv, returncode=0, stdout=json.dumps(result), stderr="")


def lsblk_runner(devices: list[dict], calls: list | None = None) -> FakeRunner:
    def handler(args: list[str]):
        if args and args[0] == "lsblk":
            return (0, json.dumps({"blockdevices": devices}), "")
        return (0, "", "")
    runner = FakeRunner(handler)
    return runner


def part(
    name: str,
    *,
    size: int = 8_000_000_000,
    fstype: str = "",
    label: str = "",
    mounts: list[str] | None = None,
    partlabel: str = "",
    ro: bool | None = None,
    uuid: str = "",
) -> dict:
    data: dict[str, Any] = {
        "name": name,
        "path": f"/dev/{name}",
        "type": "part",
        "size": size,
        "fstype": fstype,
        "label": label,
        "uuid": uuid,
        "partlabel": partlabel,
        "mountpoints": mounts or [],
    }
    if ro is not None:
        data["ro"] = ro
    return data


def disk(
    name: str,
    *,
    size: int = 64_000_000_000,
    tran: str = "usb",
    rm: bool = True,
    model: str = "KACS Test USB",
    children: list[dict] | None = None,
    dtype: str = "disk",
    fstype: str = "",
    label: str = "",
    mounts: list[str] | None = None,
) -> dict:
    data: dict[str, Any] = {
        "name": name,
        "path": f"/dev/{name}",
        "type": dtype,
        "size": size,
        "fstype": fstype,
        "label": label,
        "mountpoints": mounts or [],
        "ro": False,
        "rm": rm,
        "hotplug": rm,
        "model": model,
        "tran": tran,
        "serial": "TEST-SERIAL",
    }
    if children:
        data["children"] = children
    return data


def make_detector(
    devices: list[dict],
    *,
    cmdline: str = "",
    mounts: str = "",
    free_bytes: int | None = 1_000_000_000,
    conf_texts: dict[str, str] | None = None,
    live_medium_path: str = "/run/live/medium",
) -> tuple[StorageDetector, FakeRunner]:
    runner = lsblk_runner(devices)
    files = {"/proc/cmdline": cmdline, "/proc/mounts": mounts}
    conf = conf_texts or {}

    def conf_reader(path: str) -> str | None:
        return conf.get(path)

    def free_space(path: str) -> int | None:
        return free_bytes

    detector = StorageDetector(
        runner,
        read_text=lambda p: files.get(p, ""),
        free_space=free_space,
        conf_reader=conf_reader,
        live_medium_path=live_medium_path,
    )
    return detector, runner


LIVE_CMDLINE_TEMP = "BOOT_IMAGE=/live/vmlinuz boot=live findiso=/KACS/kacs.iso quiet"
LIVE_CMDLINE_PERSIST = LIVE_CMDLINE_TEMP + " persistence"
LIVE_CMDLINE_PERSIST_ENC = LIVE_CMDLINE_TEMP + " persistence persistence-encryption=luks"
LIVE_MOUNTS = "overlay / overlay rw 0 0\ntmpfs /run tmpfs rw 0 0\n"

PERSISTENCE_CONF = (
    "/home union\n"
    "/etc/NetworkManager/system-connections union\n"
    "/etc/openvpn union\n"
    "/etc/ssh union\n"
    "/etc/kacs union\n"
)


def live_usb_devices(*, with_persistence: bool = False, encrypted: bool = False, persistence_mounted: bool = True) -> list[dict]:
    children = [
        part("sdb1", size=40_000_000_000, fstype="vfat", label="KACS_OS", mounts=["/run/live/medium"], ro=True),
        part("sdb2", size=20_000_000_000, fstype="iso9660", label="KACS_LIVE", mounts=[]),
    ]
    if with_persistence:
        if encrypted:
            children.append(part("sdb3", size=8_000_000_000, fstype="crypto_LUKS", label="persistence", mounts=[]))
        else:
            children.append(
                part(
                    "sdb3",
                    size=8_000_000_000,
                    fstype="ext4",
                    label="persistence",
                    mounts=["/mnt/persistence"] if persistence_mounted else [],
                )
            )
    return [disk("sdb", size=64_000_000_000, tran="usb", rm=True, model="KACS Live USB", children=children)]


def host_disk_devices(*, fstype: str = "ext4", label: str = "DATA", mounted: bool = False, mountpoint: str = "/media/host") -> list[dict]:
    mounts = [mountpoint] if mounted else []
    return [
        disk(
            "sda",
            size=512_000_000_000,
            tran="sata",
            rm=False,
            model="Host NVMe/SSD",
            children=[part("sda1", size=500_000_000_000, fstype=fstype, label=label, mounts=mounts)],
        )
    ]


def installed_disk_devices(*, usb: bool = False) -> list[dict]:
    name = "sdb" if usb else "sda"
    return [
        disk(
            name,
            size=512_000_000_000 if not usb else 64_000_000_000,
            tran="usb" if usb else "sata",
            rm=usb,
            model="KACS Installed USB" if usb else "KACS Installed SSD",
            children=[
                part(f"{name}1", size=512_000_000, fstype="vfat", label="ESP", partlabel="EFI System Partition", mounts=["/boot/efi"]),
                part(f"{name}2", size=100_000_000_000, fstype="ext4", label="KACS_ROOT", mounts=["/"]),
            ],
        )
    ]


def tmp_mount_dir(tmp: Path, name: str = "mnt") -> Path:
    path = tmp / name
    path.mkdir(parents=True, exist_ok=True)
    return path
