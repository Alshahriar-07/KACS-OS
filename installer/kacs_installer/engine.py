"""Installation orchestration: validation, execution stages, progress, cancellation, cleanup."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

from .base_install import BaseInstaller
from .bootloader import BootloaderManager
from .command_runner import CommandRunner
from .discovery import Discovery
from .errors import (
    CancelledError,
    InstallerError,
    SafetyError,
    VerificationError,
)
from .install_log import InstallLogger
from .model import (
    Authorization,
    ExecutionPermit,
    FirmwareMode,
    InstallConfig,
    InstallResult,
    InstallationMode,
    ProgressEvent,
    compute_partition_plan_digest,
    compute_plan_digest,
    verify_authorization,
)
from .mount import DEFAULT_TARGET_ROOT, TargetMounts
from .partitioner import PartitionExecutor
from .planning import validate_plan
from .system_config import SystemConfigurator
from .validation import validate_config
from .verify import InstallVerifier

ProgressCallback = Callable[[ProgressEvent], None]


@dataclass
class _Stage:
    name: str
    start_percent: float
    end_percent: float


class InstallerEngine:
    """Run a complete installation from an authorized, validated configuration.

    The engine never trusts a previously discovered disk state: it re-discovers
    the live source and target disk, re-validates the partition plan and requires
    an authorization digest matching the exact current configuration.
    """

    def __init__(
        self,
        runner: CommandRunner,
        logger: InstallLogger,
        *,
        discovery: Discovery | None = None,
        target_root: str = DEFAULT_TARGET_ROOT,
        source_root: str = "/",
        executor_factory=None,
        mounts_factory=None,
        base_factory=None,
        system_factory=None,
        bootloader_factory=None,
        verifier_factory=None,
        theme_source: str | None = None,
    ):
        self.runner = runner
        self.logger = logger
        self.target_root = target_root
        self.source_root = source_root
        self.theme_source = theme_source
        self.discovery = discovery or Discovery(
            runner, logger, include_os=True, os_prober=True
        )
        self._executor_factory = executor_factory or (
            lambda r, l, t: PartitionExecutor(r, l)
        )
        self._mounts_factory = mounts_factory or (
            lambda r, l, t: TargetMounts(r, l, target_root=t)
        )
        self._base_factory = base_factory or (
            lambda r, l, t, live_source: BaseInstaller(
                r,
                l,
                target_root=t,
                medium_mount=(live_source.medium_mount if live_source and live_source.medium_mount else "/run/live/medium"),
                source_root=self.source_root,
            )
        )
        self._system_factory = system_factory or (
            lambda r, l, t: SystemConfigurator(r, l, target_root=t)
        )
        if bootloader_factory is None:
            if theme_source is not None:
                self._bootloader_factory = lambda r, l, t: BootloaderManager(
                    r, l, target_root=t, theme_source=theme_source
                )
            else:
                self._bootloader_factory = lambda r, l, t: BootloaderManager(r, l, target_root=t)
        else:
            self._bootloader_factory = bootloader_factory
        self._verifier_factory = verifier_factory or (
            lambda r, l, t: InstallVerifier(r, l, target_root=t, check_mountpoint=True)
        )

    @staticmethod
    def _emit(callback: ProgressCallback | None, event: ProgressEvent) -> None:
        if callback is None:
            return
        try:
            callback(event)
        except Exception:
            # A misbehaving UI callback must never abort a destructive install.
            pass

    @staticmethod
    def _check_cancel(cancel_event: threading.Event | None) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise CancelledError("Installation cancelled")

    def install(
        self,
        config: InstallConfig,
        authorization: Authorization,
        *,
        cancel_event: threading.Event | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> InstallResult:
        started = time.monotonic()
        self.logger.register_secret(config.password)
        self.runner.default_cancel_event = cancel_event
        result = InstallResult(
            success=False,
            log_path=str(self.logger.path) if self.logger.path else "",
        )
        emit = lambda event: self._emit(progress_callback, event)
        mounts = None
        cleanup_errors: list[str] = []
        stage_name = "validate"

        def progress(stage: str, message: str, percent: float, status: str = "update", cancellable: bool = False) -> None:
            self.logger.info(f"[{percent:5.1f}%] {stage}: {message}")
            emit(
                ProgressEvent(
                    stage=stage,
                    message=message,
                    overall_percent=percent,
                    status=status,
                    cancellable=cancellable,
                )
            )

        try:
            stage_name = "validate"
            progress("validate", "Validating installation configuration and authorization", 1.0, "start")
            validate_config(config)
            if config.plan.mode != config.mode:
                raise SafetyError("Configuration mode does not match the partition plan mode")
            if config.plan.firmware != config.firmware:
                raise SafetyError("Configuration firmware mode does not match the partition plan")
            if config.plan.disk_path != config.disk_path:
                raise SafetyError("Configuration target disk does not match the partition plan")
            verify_authorization(config, authorization)
            progress("validate", "Configuration valid; typed authorization matches the current plan", 3.0, "done")
            self._check_cancel(cancel_event)

            stage_name = "discover"
            progress("discover", "Re-checking disks, live source and existing operating systems", 4.0, "start")
            discovered = self.discovery.discover()
            if discovered.firmware != config.firmware:
                raise SafetyError(
                    f"Firmware mode changed: configuration expects {config.firmware.value}, "
                    f"system is currently booted in {discovered.firmware.value} mode"
                )
            target_disk = next((d for d in discovered.disks if d.path == config.disk_path), None)
            if target_disk is None:
                raise SafetyError(f"Target disk {config.disk_path} is no longer present")
            validate_plan(
                config.plan,
                target_disk,
                os_result=discovered.os_detection,
                live_source=discovered.live_source,
            )
            if config.mode == InstallationMode.USB_INSTALL and discovered.live_source.disk_path == target_disk.path:
                raise SafetyError("Refusing to install onto the USB device that is running the live session")
            self.logger.info(
                "Target disk re-validated: "
                f"{target_disk.path} ({target_disk.kind.label}, {target_disk.size_bytes} bytes); "
                f"live source disk={discovered.live_source.disk_path or 'none'}"
            )
            permit = ExecutionPermit(
                authorization_digest=compute_plan_digest(config),
                plan_digest=compute_partition_plan_digest(config.plan),
                disk_path=target_disk.path,
                firmware=config.firmware.value,
            )
            progress("discover", "Target disk re-validated; live medium is not the target", 6.0, "done")
            self._check_cancel(cancel_event)

            stage_name = "partition"
            progress("partition", "Applying partition plan and creating filesystems", 8.0, "start", cancellable=False)
            executor = self._executor_factory(self.runner, self.logger, self.target_root)
            resolved = executor.apply_plan(
                config.plan,
                permit,
                os_result=discovered.os_detection,
                live_source=discovered.live_source,
            )
            result.resolved_partitions = list(resolved)
            progress(
                "partition",
                "Partitions ready: "
                + ", ".join(f"{p.role.value}={p.path}" for p in resolved),
                20.0,
                "done",
            )
            self._check_cancel(cancel_event)

            stage_name = "mount"
            progress("mount", "Mounting target filesystems", 21.0, "start")
            mounts = self._mounts_factory(self.runner, self.logger, self.target_root)
            mounts.mount_target(resolved)
            progress("mount", "Target root, /home and EFI System Partition mounted", 25.0, "done")
            self._check_cancel(cancel_event)

            stage_name = "base"
            progress("base", "Verifying live medium integrity and installing the KACS base system", 26.0, "start")
            base_installer = self._base_factory(self.runner, self.logger, self.target_root, discovered.live_source)
            source_kind = base_installer.install()
            progress("base", "Base system extracted from the verified live image", 70.0, "done")
            self._check_cancel(cancel_event)

            stage_name = "system"
            progress("system", "Preparing chroot, creating user account and configuring the system", 71.0, "start")
            mounts.bind_for_chroot()
            system = self._system_factory(self.runner, self.logger, self.target_root)
            system.create_user(config.username, config.full_name, config.password)
            system.configure_system(config, resolved)
            progress("system", "User account, hostname, locale, keyboard, timezone, network and fstab configured", 82.0, "done")
            self._check_cancel(cancel_event)

            stage_name = "bootloader"
            progress("bootloader", "Installing GRUB and generating the boot menu", 83.0, "start")
            bootloader = self._bootloader_factory(self.runner, self.logger, self.target_root)
            boot_result = bootloader.configure(config, resolved, discovered.os_detection)
            progress(
                "bootloader",
                f"Bootloader configured ({boot_result.bootloader}); GRUB menu generated",
                93.0,
                "done",
            )
            self._check_cancel(cancel_event)

            stage_name = "verify"
            progress("verify", "Verifying the installed system and boot configuration", 94.0, "start")
            verifier = self._verifier_factory(self.runner, self.logger, self.target_root)
            report = verifier.verify(
                config,
                resolved,
                discovered.os_detection,
                boot_result,
                log_lines=list(self.logger.lines),
                source_kind=source_kind,
                integrity_note=getattr(base_installer, "integrity_note", ""),
            )
            result.verification = report
            if not report.ok:
                failures = "; ".join(f"{c.name}: {c.detail}" for c in report.failures)
                raise VerificationError(f"Post-install verification failed: {failures}", report)
            progress("verify", f"Verification passed ({len(report.checks)} checks)", 98.0, "done")
            result.success = True
        except CancelledError as exc:
            result.cancelled = True
            result.error = str(exc) or "Installation cancelled"
            self.logger.warning(f"Installation cancelled during stage '{stage_name}'")
            emit(
                ProgressEvent(
                    stage=stage_name,
                    message=result.error,
                    overall_percent=98.0,
                    status="cancelled",
                )
            )
        except VerificationError as exc:
            result.error = str(exc)
            if exc.report is not None:
                result.verification = exc.report
            self.logger.error(f"Verification failed: {result.error}")
            emit(ProgressEvent(stage=stage_name, message=result.error, overall_percent=95.0, status="error"))
        except InstallerError as exc:
            result.error = str(exc)
            self.logger.error(f"Installation failed during stage '{stage_name}': {result.error}")
            emit(ProgressEvent(stage=stage_name, message=result.error, overall_percent=0.0, status="error"))
        except Exception as exc:  # defensive: always clean up and report
            result.error = f"Unexpected installer error during stage '{stage_name}': {type(exc).__name__}: {exc}"
            self.logger.error(result.error)
            emit(ProgressEvent(stage=stage_name, message=result.error, overall_percent=0.0, status="error"))
        finally:
            self.runner.default_cancel_event = None
            if mounts is not None:
                progress("cleanup", "Unmounting target filesystems", 99.0, "start")
                cleanup_errors = mounts.cleanup()
                if cleanup_errors:
                    for err in cleanup_errors:
                        self.logger.error(err)
                    if result.error:
                        result.error = result.error + "; cleanup: " + "; ".join(cleanup_errors)
                    else:
                        result.success = False
                        result.error = "Cleanup failed: " + "; ".join(cleanup_errors)
                    emit(
                        ProgressEvent(
                            stage="cleanup",
                            message="; ".join(cleanup_errors),
                            overall_percent=99.5,
                            status="error",
                        )
                    )
                else:
                    progress("cleanup", "Target filesystems unmounted", 100.0, "done")
            result.duration_s = time.monotonic() - started
            if result.success:
                self.logger.info(
                    f"Installation completed successfully in {result.duration_s:.1f}s"
                )
            else:
                self.logger.info(
                    f"Installation did not complete: cancelled={result.cancelled}, "
                    f"duration={result.duration_s:.1f}s, error={result.error}"
                )
        return result
