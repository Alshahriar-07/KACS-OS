"""KACS OS graphical installer wizard (GTK3).

13-step wizard: Welcome, Language, Keyboard, Network, Installation Type,
Storage Device, Partition Configuration, User Account, System Configuration,
Summary, Progress, Complete, Reboot.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango  # noqa: E402

from .. import __version__  # noqa: E402
from ..command_runner import CommandRunner  # noqa: E402
from ..discovery import Discovery, DiscoveryResult  # noqa: E402
from ..engine import InstallerEngine  # noqa: E402
from ..errors import InstallerError  # noqa: E402
from ..install_log import InstallLogger  # noqa: E402
from ..model import (  # noqa: E402
    DiskKind,
    FirmwareMode,
    InstallResult,
    InstallationMode,
    PartitionAction,
    PartitionPlan,
    PartitionRole,
    ProgressEvent,
    authorize,
    expected_confirmation_phrase,
)
from ..validation import (  # noqa: E402
    COMMON_TIMEZONES,
    KEYBOARD_LAYOUTS,
    LANGUAGES,
    validate_config,
    validate_full_name,
    validate_hostname,
    validate_keyboard,
    validate_password,
    validate_timezone,
    validate_username,
)
from .state import (  # noqa: E402
    MANUAL_ROLES,
    MODE_DESCRIPTIONS,
    MODE_LABELS,
    WizardState,
    human_size,
)

APP_TITLE = "KACS OS Installer"
STEP_TITLES = [
    "Welcome",
    "Language",
    "Keyboard",
    "Network",
    "Installation Type",
    "Storage Device",
    "Partition Configuration",
    "User Account",
    "System Configuration",
    "Summary",
    "Progress",
    "Complete",
    "Reboot",
]

KACS_CSS = """
window.kacs-installer { background-color: #0C1116; color: #F2F6F8; }
.kacs-root { background-color: #0C1116; }
.kacs-header { background-color: #162029; border-bottom: 1px solid #1E2A33; padding: 14px 24px; }
.kacs-title { font-size: 20px; font-weight: bold; color: #F2F6F8; }
.kacs-subtitle { font-size: 11px; color: #8FA0AC; }
.kacs-step-counter { font-size: 11px; color: #00CDF7; font-weight: bold; }
.kacs-footer { background-color: #162029; border-top: 1px solid #1E2A33; padding: 12px 24px; }
.kacs-page-title { font-size: 26px; font-weight: bold; color: #F2F6F8; }
.kacs-page-desc { font-size: 13px; color: #8FA0AC; }
.kacs-card { background-color: #162029; border: 1px solid #1E2A33; border-radius: 8px; padding: 16px; }
.kacs-card-title { font-size: 14px; font-weight: bold; color: #00CDF7; }
.kacs-body { font-size: 13px; color: #F2F6F8; }
.kacs-muted { font-size: 12px; color: #8FA0AC; }
.kacs-warning { background-color: #2A2118; border: 1px solid #FFB547; border-radius: 8px; padding: 14px; color: #FFB547; }
.kacs-danger { background-color: #2A1719; border: 1px solid #FF5C6C; border-radius: 8px; padding: 14px; color: #FFD5DA; }
.kacs-success { background-color: #122720; border: 1px solid #00CBAE; border-radius: 8px; padding: 14px; color: #00CBAE; }
.kacs-error { color: #FF5C6C; font-size: 12px; }
.kacs-ok { color: #00CBAE; font-size: 12px; }
.kacs-accent { color: #00CDF7; }
.kacs-monospace { font-family: monospace; font-size: 11px; }
textview.kacs-log, textview.kacs-log text { background-color: #0C1116; color: #C8D6DF; font-family: monospace; font-size: 11px; }
.kacs-phrase { font-family: monospace; font-size: 16px; font-weight: bold; color: #FFB547; background-color: #0C1116; padding: 10px; border: 1px solid #FFB547; border-radius: 6px; }
entry { background-color: #0C1116; background-image: none; box-shadow: none; color: #F2F6F8; border: 1px solid #1E2A33; border-radius: 4px; padding: 6px; }
entry:focus { border-color: #00CDF7; }
combobox button { background-color: #0C1116; background-image: none; box-shadow: none; color: #F2F6F8; border: 1px solid #1E2A33; border-radius: 4px; padding: 4px 10px; }
combobox arrow { color: #8FA0AC; }
combobox window { background-color: #162029; color: #F2F6F8; }
combobox window cell { padding: 6px 10px; }
combobox window cell:selected { background-color: #1B2C38; color: #00CDF7; }
button { background-color: #1E2A33; background-image: none; box-shadow: none; text-shadow: none; color: #F2F6F8; border: 1px solid #2A3A45; border-radius: 4px; padding: 8px 18px; }
button:hover { background-color: #253744; background-image: none; border-color: #00CDF7; }
button:active { background-color: #142028; }
button:disabled { background-color: #162029; background-image: none; color: #5B6B76; border-color: #1E2A33; }
button.kacs-primary { background-color: #00CDF7; background-image: none; color: #0C1116; font-weight: bold; border-color: #00CDF7; }
button.kacs-primary:hover { background-color: #4ADDFB; background-image: none; }
button.kacs-primary:disabled { background-color: #1E4654; background-image: none; color: #7FA6B3; border-color: #1E4654; }
button.kacs-danger-button { background-color: #FF5C6C; background-image: none; color: #0C1116; font-weight: bold; border-color: #FF5C6C; }
button.kacs-danger-button:hover { background-color: #FF7C89; background-image: none; }
button.kacs-danger-button:disabled { background-color: #4A2A2E; background-image: none; color: #8A6A6E; border-color: #4A2A2E; }
button.kacs-flat { background-color: transparent; background-image: none; color: #8FA0AC; border-color: transparent; }
list { background-color: #0C1116; color: #F2F6F8; }
list row { padding: 8px; border-bottom: 1px solid #1E2A33; }
list row:selected { background-color: #1B2C38; }
.disk-row-title { font-size: 14px; font-weight: bold; color: #F2F6F8; }
.disk-row-sub { font-size: 11px; color: #8FA0AC; }
progressbar trough { background-color: #0C1116; border: 1px solid #1E2A33; border-radius: 6px; }
progressbar progress { background-color: #00CDF7; border-radius: 6px; }
checkbutton, radiobutton { color: #F2F6F8; }
label { color: #F2F6F8; }
"""

ROLE_COLORS = {
    PartitionRole.ESP: "#00CDF7",
    PartitionRole.ROOT: "#00CBAE",
    PartitionRole.HOME: "#4C9AFF",
    PartitionRole.SWAP: "#FFB547",
    PartitionRole.BIOS_GRUB: "#9B7BFF",
    PartitionRole.DATA: "#546575",
}


def kacs_icon_path() -> str | None:
    candidates = [
        "/usr/share/kacs/assets/icon.png",
        str(Path(__file__).resolve().parents[3] / "Assest" / "icon.png"),
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None


def clear_container(container: Gtk.Container) -> None:
    for child in list(container.get_children()):
        container.remove(child)
        child.destroy()


def make_title(title: str, description: str = "") -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_margin_bottom(12)
    label = Gtk.Label(label=title, xalign=0)
    label.get_style_context().add_class("kacs-page-title")
    box.pack_start(label, False, False, 0)
    if description:
        desc = Gtk.Label(label=description, xalign=0)
        desc.set_line_wrap(True)
        desc.get_style_context().add_class("kacs-page-desc")
        box.pack_start(desc, False, False, 0)
    return box


def make_scrolled(child: Gtk.Widget) -> Gtk.ScrolledWindow:
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.set_shadow_type(Gtk.ShadowType.NONE)
    # Non-overlay scrollbars make it obvious when a page has more content.
    scroll.set_overlay_scrolling(False)
    scroll.add(child)
    return scroll


class DiskMap(Gtk.DrawingArea):
    """Visual partition/offset map for a disk and its planned partitions."""

    def __init__(self):
        super().__init__()
        self.disk = None
        self.plan: PartitionPlan | None = None
        self.set_size_request(-1, 96)
        self.connect("draw", self._draw)

    def set_data(self, disk, plan: PartitionPlan | None) -> None:
        self.disk = disk
        self.plan = plan
        self.queue_draw()

    def _draw(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        cr.set_source_rgb(0.047, 0.067, 0.086)
        cr.rectangle(0, 0, width, height)
        cr.fill()
        if self.disk is None or self.disk.size_bytes <= 0:
            cr.set_source_rgb(0.56, 0.63, 0.67)
            cr.set_font_size(12)
            cr.move_to(14, height / 2)
            cr.show_text("No disk selected")
            return
        total = float(self.disk.size_bytes)
        margin = 8.0
        bar_y = 20.0
        bar_h = 44.0
        usable = width - 2 * margin
        cr.set_source_rgb(0.118, 0.165, 0.2)
        cr.rectangle(margin, bar_y, usable, bar_h)
        cr.fill()
        entries = list(self.plan.entries) if self.plan else list(self.disk.partitions)
        for entry in entries:
            start = float(getattr(entry, "start_bytes", 0))
            size = float(getattr(entry, "size_bytes", 0))
            if size <= 0:
                continue
            x = margin + usable * (start / total)
            w = max(1.5, usable * (size / total))
            role = getattr(entry, "role", PartitionRole.DATA)
            action = getattr(entry, "action", PartitionAction.PRESERVE)
            color = ROLE_COLORS.get(role, "#546575")
            if action == PartitionAction.DELETE:
                color = "#FF5C6C"
            elif action == PartitionAction.PRESERVE:
                color = "#3B4B57"
            cr.set_source_rgb(*self._hex(color))
            cr.rectangle(x, bar_y, max(1.0, w - 1.0), bar_h)
            cr.fill()
            if w > 64:
                cr.set_source_rgb(0.047, 0.067, 0.086)
                cr.set_font_size(10)
                text = f"{role.value.upper()}\n{human_size(int(size))}"
                lines = text.split("\n")
                for idx, line in enumerate(lines):
                    cr.move_to(x + 6, bar_y + 17 + idx * 13)
                    cr.show_text(line[:16])
        # Legend below the bar.
        cr.set_font_size(10)
        x = margin
        y = height - 12
        if self.plan:
            seen: list[tuple[str, str]] = []
            for entry in self.plan.entries:
                if entry.role == PartitionRole.DATA and entry.action == PartitionAction.PRESERVE:
                    label, color = "Preserved data", "#3B4B57"
                elif entry.role == PartitionRole.DATA and entry.action == PartitionAction.DELETE:
                    label, color = "Delete", "#FF5C6C"
                else:
                    label = f"{entry.role.value} ({entry.action.value})"
                    color = ROLE_COLORS.get(entry.role, "#546575")
                if (label, color) not in seen:
                    seen.append((label, color))
            for label, color in seen:
                cr.set_source_rgb(*self._hex(color))
                cr.rectangle(x, y - 8, 10, 10)
                cr.fill()
                cr.set_source_rgb(0.78, 0.84, 0.87)
                cr.move_to(x + 14, y)
                cr.show_text(label)
                x += 22 + len(label) * 6
                if x > width - 120:
                    break
        return False

    @staticmethod
    def _hex(value: str) -> tuple[float, float, float]:
        value = value.lstrip("#")
        return tuple(int(value[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


class InstallerWizard(Gtk.Window):
    def __init__(self, self_test: bool = False, fullscreen: bool = False):
        super().__init__(title=APP_TITLE)
        self.set_default_size(1160, 780)
        self.set_size_request(980, 680)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("kacs-installer")
        self.state_wizard = WizardState()
        self.self_test = self_test
        self.fullscreen_mode = fullscreen
        self.logger: InstallLogger | None = None
        self.cancel_event = threading.Event()
        self.install_result: InstallResult | None = None
        self.install_thread: threading.Thread | None = None
        self.install_config = None
        self._discovering = False
        self._network_lines: list[str] = []
        self._page_builders: dict[int, Callable[[], None]] = {}
        self._next_handler: Callable[[], bool] | None = None
        self._load_css()
        self._build_shell()
        self.show_all()
        if fullscreen:
            self.fullscreen()
        self.set_step(0)
        icon = kacs_icon_path()
        if icon and self.get_screen():
            try:
                self.set_icon_from_file(icon)
            except GLib.Error:
                pass
        GLib.idle_add(self.refresh_discovery)

    # ------------------------------------------------------------------ styling
    def _load_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(KACS_CSS.encode("utf-8"))
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    # ------------------------------------------------------------------ shell
    def _build_shell(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.get_style_context().add_class("kacs-root")
        self.add(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        header.get_style_context().add_class("kacs-header")
        icon = kacs_icon_path()
        if icon:
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon, 44, 44, True)
                header.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)
            except GLib.Error:
                pass
        brand = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        title = Gtk.Label(label="KACS OS", xalign=0)
        title.get_style_context().add_class("kacs-title")
        subtitle = Gtk.Label(label="Installer  ·  Kali Agentic Cyber Security OS", xalign=0)
        subtitle.get_style_context().add_class("kacs-subtitle")
        brand.pack_start(title, False, False, 0)
        brand.pack_start(subtitle, False, False, 0)
        header.pack_start(brand, False, False, 0)
        self.header_status = Gtk.Label(label="", xalign=1)
        self.header_status.get_style_context().add_class("kacs-muted")
        header.pack_end(self.header_status, False, False, 0)
        self.step_counter = Gtk.Label(label="", xalign=1)
        self.step_counter.get_style_context().add_class("kacs-step-counter")
        header.pack_end(self.step_counter, False, False, 10)
        root.pack_start(header, False, False, 0)

        self.stack = Gtk.Stack()
        # No animated transition: pages are rebuilt when entering steps that
        # depend on discovery/state, and an in-flight crossfade can otherwise
        # leave the stack showing a stale page after rapid Back/Next changes.
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.set_margin_start(28)
        body.set_margin_end(28)
        body.set_margin_top(18)
        body.set_margin_bottom(12)
        body.pack_start(self.stack, True, True, 0)
        root.pack_start(body, True, True, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.get_style_context().add_class("kacs-footer")
        self.back_button = Gtk.Button(label="Back")
        self.back_button.connect("clicked", lambda *_: self.go_back())
        footer.pack_start(self.back_button, False, False, 0)
        self.footer_message = Gtk.Label(label="", xalign=0)
        self.footer_message.set_ellipsize(Pango.EllipsizeMode.END)
        self.footer_message.get_style_context().add_class("kacs-muted")
        footer.pack_start(self.footer_message, True, True, 8)
        self.next_button = Gtk.Button(label="Next")
        self.next_button.get_style_context().add_class("kacs-primary")
        self.next_button.connect("clicked", lambda *_: self.go_next())
        footer.pack_end(self.next_button, False, False, 0)
        root.pack_start(footer, False, False, 0)
        self.footer = footer

        self._page_builders = {
            0: self._page_welcome,
            1: self._page_language,
            2: self._page_keyboard,
            3: self._page_network,
            4: self._page_mode,
            5: self._page_storage,
            6: self._page_partitions,
            7: self._page_user,
            8: self._page_system,
            9: self._page_summary,
            10: self._page_progress,
            11: self._page_complete,
            12: self._page_reboot,
        }
        self._built: dict[int, Gtk.Widget] = {}

    def _ensure_page(self, index: int) -> Gtk.Widget:
        if index not in self._built:
            widget = self._page_builders[index]()
            self._built[index] = widget
            self.stack.add_named(widget, f"step{index}")
            # GtkStack ignores set_visible_child() for a child that has not been
            # shown yet, so show the newly built page before switching to it.
            widget.show_all()
        return self._built[index]

    def set_step(self, index: int) -> None:
        self.current_step = index
        widget = self._ensure_page(index)
        self.stack.set_visible_child(widget)
        self.step_counter.set_text(f"Step {index + 1} of {len(STEP_TITLES)}  ·  {STEP_TITLES[index]}")
        self.back_button.set_visible(index not in (0, 10, 11, 12))
        self.next_button.set_visible(index not in (10, 12))
        self.next_button.set_sensitive(index != 0 or self.state_wizard.discovery is not None)
        if index == 9:
            self.next_button.set_label("Install KACS OS")
            self.next_button.get_style_context().add_class("kacs-danger-button")
            self.next_button.get_style_context().remove_class("kacs-primary")
        elif index == 11:
            self.next_button.set_label("Continue")
            self.next_button.get_style_context().remove_class("kacs-danger-button")
            self.next_button.get_style_context().add_class("kacs-primary")
        else:
            self.next_button.set_label("Next")
            self.next_button.get_style_context().remove_class("kacs-danger-button")
            self.next_button.get_style_context().add_class("kacs-primary")
        if index == 12:
            self.footer_message.set_text("Remove the installation medium before booting the installed system.")
        else:
            self.footer_message.set_text("")
        self._refresh_header()
        self._on_enter_page(index)

    def _refresh_header(self) -> None:
        st = self.state_wizard
        parts = [f"Firmware: {st.firmware.value.upper()}"]
        disk = st.disk()
        if disk is not None:
            parts.append(f"Target: {disk.path}")
        self.header_status.set_text("   ".join(parts))

    def go_back(self) -> None:
        if self.current_step > 0:
            self.set_step(self.current_step - 1)

    def go_next(self) -> None:
        handler = self._next_handler
        if handler is not None and not handler():
            return
        if self.current_step < len(STEP_TITLES) - 1:
            self.set_step(self.current_step + 1)

    def _on_enter_page(self, index: int) -> None:
        fn = {
            1: self._enter_language,
            2: self._enter_keyboard,
            3: self._enter_network,
            4: self._enter_mode,
            5: self._enter_storage,
            6: self._enter_partitions,
            8: self._enter_system,
            9: self._enter_summary,
            11: self._enter_complete,
        }.get(index)
        if fn:
            fn()

    # ------------------------------------------------------------------ discovery
    def refresh_discovery(self) -> bool:
        if self._discovering:
            return False
        if self.state_wizard.discovery is not None and os.geteuid() != 0:
            # Re-discovery requires only read-only commands, so non-root works;
            # this branch exists solely to avoid accidental double triggers.
            pass
        self._discovering = True
        self.footer_message.set_text("Detecting disks, firmware mode and existing operating systems…")
        self.next_button.set_sensitive(False)

        def worker() -> None:
            try:
                logger = InstallLogger(None)
                runner = CommandRunner(logger)
                discovery = Discovery(
                    runner,
                    logger,
                    include_os=True,
                    os_prober=shutil.which("os-prober") is not None,
                )
                result = discovery.discover()
                GLib.idle_add(self._discovery_done, result, None)
            except Exception as exc:  # report, do not crash the wizard
                GLib.idle_add(self._discovery_done, None, f"{type(exc).__name__}: {exc}")

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _discovery_done(self, result: DiscoveryResult | None, error: str | None) -> bool:
        self._discovering = False
        st = self.state_wizard
        if result is not None:
            st.discovery = result
            if st.disk_path is None or st.disk(st.disk_path) is None:
                candidates = st.disks_for_mode()
                if candidates and st.mode != InstallationMode.DUAL_BOOT:
                    st.select_disk(candidates[0].path)
            if not st.username:
                st.username = "kacsuser"
                st.full_name = "KACS User"
            self.footer_message.set_text(
                f"Found {len(st.disks)} disk(s), {len(st.detected_oses)} installed OS(es), "
                f"live disk: {st.live_source.disk_path if st.live_source else 'not detected'}."
            )
            self._refresh_header()
            self._refresh_current_page()
            self.next_button.set_sensitive(True)
        else:
            self.footer_message.set_text(f"Discovery failed: {error}")
            self.next_button.set_sensitive(False)
        if self.self_test:
            self._run_self_test()
        return False

    def _rebuild_page(self, idx: int) -> None:
        """Replace a lazily-built page with a freshly constructed one."""
        builder = self._page_builders.get(idx)
        if builder is None or idx in (10, 11, 12):
            return
        old = self._built.pop(idx, None)
        if old is not None:
            self.stack.remove(old)
            old.destroy()
        new = builder()
        self._built[idx] = new
        self.stack.add_named(new, f"step{idx}")
        new.show_all()
        if idx == self.current_step:
            self.stack.set_visible_child(new)

    def _refresh_current_page(self) -> None:
        # Rebuild pages that depend on discovery/state.
        idx = self.current_step
        if idx not in (10, 11, 12):
            self._rebuild_page(idx)
            if idx not in (5, 6):
                self._on_enter_page(idx)
            self._refresh_header()
            self.next_button.set_sensitive(
                not (idx == 0 and self.state_wizard.discovery is None)
            )

    def _run_self_test(self) -> None:
        st = self.state_wizard
        print(
            "KACS_GUI_READY "
            f"version={__version__} firmware={st.firmware.value} disks={len(st.disks)} "
            f"oses={len(st.detected_oses)} live={st.live_source.disk_path if st.live_source else 'none'}",
            flush=True,
        )
        # Walk through every page headlessly to catch construction errors.
        for idx in range(len(STEP_TITLES) - 1):
            try:
                self.set_step(idx)
            except Exception as exc:  # pragma: no cover - smoke failure visible
                print(f"KACS_GUI_PAGE_ERROR step={idx} error={type(exc).__name__}: {exc}", flush=True)
        print("KACS_GUI_SELFTEST_OK", flush=True)
        GLib.timeout_add(300, Gtk.main_quit)

    # ------------------------------------------------------------------ page 0
    def _page_welcome(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.pack_start(
            make_title(
                "Welcome to KACS OS",
                "Install KACS OS on a physical disk, dual-boot alongside an existing "
                "operating system, or create a bootable USB installation.",
            ),
            False,
            False,
            0,
        )
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("kacs-card")
        rows = [
            ("Live session first", "This installer runs from the KACS OS live medium. Nothing is changed until you confirm the summary."),
            ("No silent changes", "Disks, partitions and boot entries are only modified after you type an explicit confirmation phrase."),
            ("What will be installed", "Kali Linux 2026.4 base with KACS OS identity, your user account and a configured GRUB bootloader."),
        ]
        for title, body in rows:
            row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(label=title, xalign=0)
            t.get_style_context().add_class("kacs-card-title")
            b = Gtk.Label(label=body, xalign=0)
            b.set_line_wrap(True)
            b.get_style_context().add_class("kacs-body")
            row.pack_start(t, False, False, 0)
            row.pack_start(b, False, False, 0)
            card.pack_start(row, False, False, 0)
        page.pack_start(card, False, False, 0)

        warn = Gtk.Label(
            label="Important limitations: Secure Boot is not supported by this build; "
            "BIOS/Legacy support is limited to disks with an embedding gap or a BIOS Boot "
            "Partition; existing OS partitions are never resized automatically. "
            "This installer has been validated in virtual machines (QEMU/KVM), not on physical hardware.",
            xalign=0,
        )
        warn.set_line_wrap(True)
        warn.get_style_context().add_class("kacs-warning")
        page.pack_start(warn, False, False, 0)

        self.welcome_status = Gtk.Label(label="Detecting hardware…", xalign=0)
        self.welcome_status.set_line_wrap(True)
        self.welcome_status.get_style_context().add_class("kacs-muted")
        page.pack_start(self.welcome_status, False, False, 0)

        refresh = Gtk.Button(label="Refresh hardware detection")
        refresh.set_halign(Gtk.Align.START)
        refresh.connect("clicked", lambda *_: self.refresh_discovery())
        page.pack_start(refresh, False, False, 0)

        def on_next() -> bool:
            if self.state_wizard.discovery is None:
                self.footer_message.set_text("Wait for hardware detection to finish.")
                return False
            return True

        self._next_handler = on_next
        return page

    # ------------------------------------------------------------------ page 1
    def _page_language(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.pack_start(
            make_title(
                "Language",
                "Choose the language used for the installed system locale.",
            ),
            False,
            False,
            0,
        )
        combo = Gtk.ComboBoxText()
        self._languages = LANGUAGES
        for idx, (code, name, locale) in enumerate(LANGUAGES):
            combo.append(str(idx), f"{name}  —  {locale}")
        active_lang = 0
        for idx, (code, _name, locale) in enumerate(LANGUAGES):
            if code == self.state_wizard.language_code or locale == self.state_wizard.locale:
                active_lang = idx
                break
        combo.set_active(active_lang)
        if self._languages:
            self.state_wizard.apply_language(self._languages[active_lang][0])

        def changed(widget):
            idx = widget.get_active()
            if 0 <= idx < len(self._languages):
                self.state_wizard.apply_language(self._languages[idx][0])

        combo.connect("changed", changed)
        self.language_combo = combo
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("kacs-card")
        l = Gtk.Label(label="System language", xalign=0)
        l.get_style_context().add_class("kacs-card-title")
        box.pack_start(l, False, False, 0)
        box.pack_start(combo, False, False, 0)
        page.pack_start(box, False, False, 0)
        self._next_handler = lambda: True
        return page

    def _enter_language(self) -> None:
        if hasattr(self, "language_combo"):
            for idx, (code, _name, locale) in enumerate(self._languages):
                if code == self.state_wizard.language_code or locale == self.state_wizard.locale:
                    self.language_combo.set_active(idx)
                    return
            self.language_combo.set_active(0)

    # ------------------------------------------------------------------ page 2
    def _page_keyboard(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.pack_start(
            make_title(
                "Keyboard",
                "Select the keyboard layout for the console and graphical session.",
            ),
            False,
            False,
            0,
        )
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("kacs-card")
        l = Gtk.Label(label="Keyboard layout", xalign=0)
        l.get_style_context().add_class("kacs-card-title")
        card.pack_start(l, False, False, 0)
        combo = Gtk.ComboBoxText()
        self._keyboards = KEYBOARD_LAYOUTS
        for idx, (code, name) in enumerate(KEYBOARD_LAYOUTS):
            combo.append(str(idx), f"{name}  ({code})")
        wanted = "us-intl" if (self.state_wizard.keyboard_layout == "us" and self.state_wizard.keyboard_variant == "intl") else self.state_wizard.keyboard_layout
        active_kb = 0
        for idx, (code, _name) in enumerate(KEYBOARD_LAYOUTS):
            if code == wanted:
                active_kb = idx
                break
        combo.set_active(active_kb)
        entry = Gtk.Entry()
        entry.set_placeholder_text("Optional variant, e.g. intl, nodeadkeys")
        entry.set_text(self.state_wizard.keyboard_variant)
        entry.set_sensitive(False)

        def changed(widget):
            idx = widget.get_active()
            if 0 <= idx < len(self._keyboards):
                code = self._keyboards[idx][0]
                self.state_wizard.apply_keyboard(code)
                if code != "us-intl":
                    self.state_wizard.keyboard_variant = ""
                    entry.set_text("")
                entry.set_sensitive(code in ("us", "gb", "fr", "de", "es"))

        def variant_changed(widget):
            self.state_wizard.keyboard_variant = widget.get_text().strip()

        combo.connect("changed", changed)
        entry.connect("changed", variant_changed)
        self.keyboard_combo = combo
        self.keyboard_variant_entry = entry
        card.pack_start(combo, False, False, 0)
        card.pack_start(entry, False, False, 0)
        self.keyboard_error = Gtk.Label(label="", xalign=0)
        self.keyboard_error.get_style_context().add_class("kacs-error")
        card.pack_start(self.keyboard_error, False, False, 0)
        page.pack_start(card, False, False, 0)

        def on_next() -> bool:
            st = self.state_wizard
            st.keyboard_variant = entry.get_text().strip()
            try:
                validate_keyboard(st.keyboard_layout, st.keyboard_variant)
            except InstallerError as exc:
                self.keyboard_error.set_text(str(exc))
                return False
            self.keyboard_error.set_text("")
            return True

        self._next_handler = on_next
        return page

    def _enter_keyboard(self) -> None:
        if hasattr(self, "keyboard_variant_entry"):
            self.keyboard_variant_entry.set_text(self.state_wizard.keyboard_variant)

    # ------------------------------------------------------------------ page 3
    def _page_network(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.pack_start(
            make_title(
                "Network",
                "An internet connection is optional during installation. Existing live "
                "NetworkManager profiles can be copied to the installed system.",
            ),
            False,
            False,
            0,
        )
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.get_style_context().add_class("kacs-card")
        title = Gtk.Label(label="Network devices and connections", xalign=0)
        title.get_style_context().add_class("kacs-card-title")
        card.pack_start(title, False, False, 0)
        self.network_view = Gtk.TextView()
        self.network_view.set_editable(False)
        self.network_view.set_cursor_visible(False)
        self.network_view.get_style_context().add_class("kacs-monospace")
        self.network_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sw = make_scrolled(self.network_view)
        sw.set_size_request(-1, 190)
        card.pack_start(sw, True, True, 0)
        refresh = Gtk.Button(label="Refresh network status")
        refresh.set_halign(Gtk.Align.START)
        refresh.connect("clicked", lambda *_: self.load_network())
        card.pack_start(refresh, False, False, 0)
        page.pack_start(card, True, True, 0)
        self.network_note = Gtk.Label(
            label="No changes are made to network hardware during installation. "
            "Wireless credentials are never written to the installer log.",
            xalign=0,
        )
        self.network_note.set_line_wrap(True)
        self.network_note.get_style_context().add_class("kacs-muted")
        page.pack_start(self.network_note, False, False, 0)
        self._next_handler = lambda: True
        return page

    def _enter_network(self) -> None:
        self.load_network()

    def load_network(self) -> None:
        if not hasattr(self, "network_view"):
            return
        self._set_network_text("Querying NetworkManager…")
        nmcli = shutil.which("nmcli")

        def worker() -> None:
            if nmcli is None:
                text = "NetworkManager (nmcli) is not available in this live session.\nYou can continue offline; networking will be configured by NetworkManager on first boot."
            else:
                try:
                    result = subprocess.run(
                        [nmcli, "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"],
                        capture_output=True,
                        text=True,
                        timeout=8,
                    )
                    if result.returncode != 0:
                        text = f"NetworkManager query failed: {(result.stderr or result.stdout).strip()[:400]}"
                    else:
                        lines = [l for l in result.stdout.splitlines() if l.strip()]
                        text = "\n".join(line.replace(":", "  |  ") for line in lines) or "No network devices reported."
                except Exception as exc:
                    text = f"NetworkManager query failed: {exc}"
            GLib.idle_add(self._set_network_text, text)

        threading.Thread(target=worker, daemon=True).start()

    def _set_network_text(self, text: str) -> bool:
        if hasattr(self, "network_view"):
            self.network_view.get_buffer().set_text(text)
        return False

    # ------------------------------------------------------------------ page 4
    def _page_mode(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.pack_start(
            make_title(
                "Installation Type",
                "Choose how KACS OS should be installed. You can review the exact "
                "partition plan before anything is written.",
            ),
            False,
            False,
            0,
        )
        st = self.state_wizard
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        group = None
        self._mode_radios: dict[InstallationMode, Gtk.RadioButton] = {}
        order = [
            InstallationMode.ERASE_DISK,
            InstallationMode.DUAL_BOOT,
            InstallationMode.MANUAL,
            InstallationMode.USB_INSTALL,
        ]
        for mode in order:
            reason = st.mode_availability_reason(mode)
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.get_style_context().add_class("kacs-card")
            radio = Gtk.RadioButton.new_with_label_from_widget(group, MODE_LABELS[mode])
            group = group or radio
            radio.set_sensitive(not reason)
            if st.mode == mode:
                radio.set_active(True)
            desc = Gtk.Label(label=MODE_DESCRIPTIONS[mode], xalign=0)
            desc.set_line_wrap(True)
            desc.get_style_context().add_class("kacs-muted")
            card.pack_start(radio, False, False, 0)
            card.pack_start(desc, False, False, 0)
            if reason:
                why = Gtk.Label(label=f"Unavailable: {reason}", xalign=0)
                why.set_line_wrap(True)
                why.get_style_context().add_class("kacs-error")
                card.pack_start(why, False, False, 0)
            box.pack_start(card, False, False, 0)
            self._mode_radios[mode] = radio
            radio.connect("toggled", self._mode_toggled, mode)

        scroll = make_scrolled(box)
        page.pack_start(scroll, True, True, 0)
        if st.mode_availability_reason(st.mode):
            # Default mode is unavailable (e.g. no internal disk): pick the
            # first available mode so the wizard remains usable.
            for mode in order:
                if not st.mode_availability_reason(mode):
                    st.select_mode(mode)
                    self._mode_radios[mode].set_active(True)
                    self._mode_radios[mode].set_sensitive(True)
                    break
        self._next_handler = self._mode_next
        return page

    def _enter_mode(self) -> None:
        self._rebuild_page(4)

    def _mode_toggled(self, radio: Gtk.RadioButton, mode: InstallationMode) -> None:
        if radio.get_active():
            st = self.state_wizard
            st.select_mode(mode)
            self._refresh_header()

    def _mode_next(self) -> bool:
        st = self.state_wizard
        if st.mode_availability_reason(st.mode):
            self.footer_message.set_text(st.mode_availability_reason(st.mode))
            return False
        return True

    # ------------------------------------------------------------------ page 5
    def _page_storage(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        st = self.state_wizard
        titles = {
            InstallationMode.ERASE_DISK: (
                "Storage Device",
                "Select the internal disk to erase and install KACS OS on. "
                "This is destructive: all partitions on the chosen disk will be removed.",
            ),
            InstallationMode.MANUAL: (
                "Storage Device",
                "Select the disk that contains the partitions you want to manage manually.",
            ),
            InstallationMode.DUAL_BOOT: (
                "Storage Device",
                "Select a disk with an existing operating system and enough unallocated "
                "space, or a separate blank disk. Existing partitions are preserved.",
            ),
            InstallationMode.USB_INSTALL: (
                "Storage Device",
                "Select a separate USB storage device as the installation target. "
                "The live USB device running this session is blocked and cannot be chosen.",
            ),
        }
        title, desc = titles[st.mode]
        page.pack_start(make_title(title, desc), False, False, 0)
        if st.firmware == FirmwareMode.UEFI:
            badge = Gtk.Label(
                label="UEFI firmware detected — a GPT disk with an EFI System Partition is required.",
                xalign=0,
            )
        else:
            badge = Gtk.Label(
                label="BIOS/Legacy firmware detected — GRUB will be installed with grub-pc "
                "(GPT disks need a BIOS Boot Partition; MBR disks need an embedding gap).",
                xalign=0,
            )
        badge.set_line_wrap(True)
        badge.get_style_context().add_class("kacs-muted")
        page.pack_start(badge, False, False, 0)

        live = st.live_source
        if live and live.disk_path:
            live_box = Gtk.Label(
                label=f"Live medium in use: {live.disk_path} (mounted at {live.medium_mount or 'unknown'}) — protected, cannot be selected.",
                xalign=0,
            )
            live_box.set_line_wrap(True)
            live_box.get_style_context().add_class("kacs-warning")
            page.pack_start(live_box, False, False, 0)

        candidates = st.disks_for_mode()
        if not candidates:
            none = Gtk.Label(label="No eligible disk was found for this installation type.", xalign=0)
            none.get_style_context().add_class("kacs-danger")
            page.pack_start(none, False, False, 0)
        listbox = Gtk.ListBox()
        listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        rows: list[tuple[Gtk.ListBoxRow, object]] = []
        for disk in candidates:
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.set_margin_start(6)
            box.set_margin_end(6)
            title_lbl = Gtk.Label(
                label=f"{disk.path}  ·  {disk.kind.label}  ·  {human_size(disk.size_bytes)}  ·  {disk.model or 'Unknown model'}",
                xalign=0,
            )
            title_lbl.get_style_context().add_class("disk-row-title")
            details = [
                f"Partition table: {disk.ptype or 'none/blank'}",
                f"Transport: {disk.tran or 'unknown'}"
                + (" · rotational" if disk.rotational else ""),
            ]
            oses = st.oses_on_disk(disk.path)
            if oses:
                details.append(
                    "Detected OS: " + ", ".join(f"{o.name} {o.version}".strip() for o in oses)
                )
            if st.mode == InstallationMode.DUAL_BOOT:
                details.append(f"Unallocated space: {human_size(st.free_bytes_on_disk(disk.path))}")
            elif disk.partitions:
                details.append(
                    f"{len(disk.partitions)} existing partition(s): "
                    + ", ".join(f"{p.path} ({p.fstype or 'raw'}, {human_size(p.size_bytes)})" for p in disk.partitions[:4])
                )
            sub = Gtk.Label(label="\n".join(details), xalign=0)
            sub.set_line_wrap(True)
            sub.get_style_context().add_class("disk-row-sub")
            box.pack_start(title_lbl, False, False, 0)
            box.pack_start(sub, False, False, 0)
            row.add(box)
            listbox.add(row)
            rows.append((row, disk))

        selected_row = None
        for row, disk in rows:
            if disk.path == st.disk_path:
                selected_row = row
                break

        def row_selected(widget, row):
            if row is None:
                return
            idx = row.get_index()
            if 0 <= idx < len(candidates):
                disk = candidates[idx]
                st.select_disk(disk.path)
                self._refresh_header()
                self._storage_feedback()

        listbox.connect("row-selected", row_selected)
        page.pack_start(make_scrolled(listbox), True, True, 0)
        if selected_row is not None:
            listbox.select_row(selected_row)
        self.storage_listbox = listbox
        self.storage_candidates = candidates

        self.storage_status = Gtk.Label(label="", xalign=0)
        self.storage_status.set_line_wrap(True)
        self.storage_status.get_style_context().add_class("kacs-muted")
        page.pack_start(self.storage_status, False, False, 0)
        self.storage_detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.pack_start(self.storage_detail, True, True, 0)
        self._storage_feedback()

        def on_next() -> bool:
            disk = st.disk()
            if disk is None:
                self.footer_message.set_text("Select a storage device.")
                return False
            if not st.rebuild_plan():
                self.footer_message.set_text(st.plan_error)
                return False
            return True

        self._next_handler = on_next
        return page

    def _enter_storage(self) -> None:
        self._rebuild_page(5)

    def _storage_feedback(self) -> None:
        st = self.state_wizard
        if not hasattr(self, "storage_status"):
            return
        if st.plan_error:
            self.storage_status.set_text(st.plan_error)
            self.storage_status.get_style_context().remove_class("kacs-muted")
            self.storage_status.get_style_context().add_class("kacs-error")
        elif st.plan is not None:
            self.storage_status.set_text(
                "Planned layout: "
                + ", ".join(
                    f"{e.role.value} {e.action.value} ({human_size(e.size_bytes)})"
                    for e in st.plan.entries
                    if e.action != PartitionAction.PRESERVE
                )
            )
            self.storage_status.get_style_context().add_class("kacs-muted")
            self.storage_status.get_style_context().remove_class("kacs-error")
        else:
            self.storage_status.set_text("")

    # ------------------------------------------------------------------ page 6
    def _page_partitions(self) -> Gtk.Widget:
        st = self.state_wizard
        # The whole page is scrollable so the manual editor, overwrite warning
        # and plan table never force the wizard window beyond smaller screens
        # (for example 1024x768 or 1280x800 in a VM).
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page = content
        if st.mode == InstallationMode.MANUAL:
            desc = (
                "Assign roles to existing partitions or use unallocated space for new partitions. "
                "Existing partitions are preserved unless you explicitly assign another action."
            )
        elif st.mode == InstallationMode.DUAL_BOOT:
            desc = (
                "KACS OS will be created only in unallocated space. Existing operating system "
                "partitions are never formatted, resized or deleted."
            )
        elif st.mode == InstallationMode.USB_INSTALL:
            desc = "The entire selected USB device will be erased and used for KACS OS."
        else:
            desc = "The entire selected disk will be erased and replaced with this KACS OS layout."
        page.pack_start(make_title("Partition Configuration", desc), False, False, 0)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        if st.mode in (InstallationMode.ERASE_DISK, InstallationMode.USB_INSTALL):
            self.separate_home_check = Gtk.CheckButton(label="Separate /home partition")
            self.separate_home_check.set_active(st.layout.separate_home)
            controls.pack_start(self.separate_home_check, False, False, 0)
        else:
            self.separate_home_check = None

        swap_label = Gtk.Label(label="Swap:")
        controls.pack_start(swap_label, False, False, 0)
        self.swap_combo = Gtk.ComboBoxText()
        self._swap_choices = [0, 1, 2, 4]
        for idx, gib in enumerate(self._swap_choices):
            self.swap_combo.append(str(idx), "No swap" if gib == 0 else f"{gib} GiB")
        current_swap = int(round(st.layout.swap_bytes / (1024**3)))
        active = 0
        for idx, gib in enumerate(self._swap_choices):
            if gib == current_swap:
                active = idx
        if current_swap not in self._swap_choices:
            active = 2
        self.swap_combo.set_active(active)
        controls.pack_start(self.swap_combo, False, False, 0)
        page.pack_start(controls, False, False, 0)

        def on_layout(_widget=None):
            st.layout.separate_home = bool(
                self.separate_home_check and self.separate_home_check.get_active()
            )
            idx = self.swap_combo.get_active()
            if 0 <= idx < len(self._swap_choices):
                st.layout.swap_bytes = self._swap_choices[idx] * 1024**3
            if st.mode != InstallationMode.MANUAL:
                st.rebuild_plan()
                self._update_partition_view()

        if self.separate_home_check:
            self.separate_home_check.connect("toggled", on_layout)
        self.swap_combo.connect("changed", on_layout)

        self.manual_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        if st.mode == InstallationMode.MANUAL:
            self._build_manual_editor(self.manual_panel)
        page.pack_start(self.manual_panel, False, False, 0)

        self.disk_map = DiskMap()
        page.pack_start(self.disk_map, False, False, 0)

        self.partition_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        page.pack_start(self.partition_list, False, False, 0)

        self.partition_error = Gtk.Label(label="", xalign=0)
        self.partition_error.set_line_wrap(True)
        self.partition_error.get_style_context().add_class("kacs-error")
        page.pack_start(self.partition_error, False, False, 0)
        self.overwrite_check = None
        self.overwrite_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        page.pack_start(self.overwrite_box, False, False, 0)

        def on_next() -> bool:
            if not st.rebuild_plan():
                if st.needs_overwrite_confirmation():
                    self.footer_message.set_text(
                        "Confirm overwriting the existing OS/EFI partition to continue."
                    )
                else:
                    self.footer_message.set_text(st.plan_error)
                return False
            return True

        self._next_handler = on_next
        self._update_partition_view()
        return make_scrolled(content)

    def _enter_partitions(self) -> None:
        st = self.state_wizard
        if st.mode == InstallationMode.MANUAL and st.disk() is not None and not st.manual:
            st.default_manual()
            st.rebuild_plan()
        self._rebuild_page(6)

    def _build_manual_editor(self, parent: Gtk.Box) -> None:
        st = self.state_wizard
        disk = st.disk()
        if disk is None:
            return
        header = Gtk.Label(label="Existing partitions", xalign=0)
        header.get_style_context().add_class("kacs-card-title")
        parent.pack_start(header, False, False, 0)
        if disk.partitions:
            for part in sorted(disk.partitions, key=lambda p: (p.start_bytes, p.number)):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                info = Gtk.Label(
                    label=f"{part.path} · {human_size(part.size_bytes)} · {part.fstype or 'raw'}"
                    + (f" · {part.label}" if part.label else "")
                    + (" · ESP" if part.is_esp else ""),
                    xalign=0,
                )
                info.set_size_request(360, -1)
                info.set_ellipsize(Pango.EllipsizeMode.END)
                row.pack_start(info, False, False, 0)
                combo = Gtk.ComboBoxText()
                role, fmt = st.manual.get(part.path, ("preserve", False))
                for idx, (value, label) in enumerate(MANUAL_ROLES):
                    combo.append(value, label)
                combo.set_active_id(role)
                fmt_check = Gtk.CheckButton(label="Format")
                fmt_check.set_active(bool(fmt))
                fmt_check.set_sensitive(role in ("root", "home", "swap", "esp", "bios_grub"))

                def make_handler(path=part.path, c=combo, fc=fmt_check):
                    def on_role(widget):
                        value = widget.get_active_id() or "preserve"
                        fc.set_sensitive(value in ("root", "home", "swap", "esp", "bios_grub"))
                        if value == "preserve":
                            fc.set_active(False)
                        st.set_manual(path, value, fc.get_active())
                        self._update_partition_view()

                    def on_format(widget):
                        value = c.get_active_id() or "preserve"
                        st.set_manual(path, value, widget.get_active())
                        self._update_partition_view()

                    return on_role, on_format

                on_role, on_format = make_handler()
                combo.connect("changed", lambda w, h=on_role: h(w))
                fmt_check.connect("toggled", lambda w, h=on_format: h(w))
                row.pack_start(combo, True, True, 0)
                row.pack_start(fmt_check, False, False, 0)
                parent.pack_start(row, False, False, 0)
        else:
            empty = Gtk.Label(label="This disk has no existing partitions (blank disk).", xalign=0)
            empty.get_style_context().add_class("kacs-muted")
            parent.pack_start(empty, False, False, 0)
        self.manual_auto_check = Gtk.CheckButton(
            label="Automatically create missing root / ESP / swap partitions in unallocated space"
        )
        self.manual_auto_check.set_active(st.auto_free_space)
        self.manual_auto_check.connect("toggled", self._manual_auto_toggled)
        parent.pack_start(self.manual_auto_check, False, False, 0)

    def _manual_auto_toggled(self, widget: Gtk.CheckButton) -> None:
        self.state_wizard.auto_free_space = widget.get_active()
        self.state_wizard.allow_os_overwrite = False
        self.state_wizard.rebuild_plan()
        self._update_partition_view()

    def _update_partition_view(self) -> None:
        st = self.state_wizard
        if not hasattr(self, "partition_list"):
            return
        self.disk_map.set_data(st.disk(), st.plan)
        clear_container(self.partition_list)
        if st.plan is not None:
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            for text, width in (("Role", 100), ("Action", 90), ("Mount", 100), ("Size", 100), ("Filesystem", 100), ("Device", 140), ("Label", 140)):
                lbl = Gtk.Label(label=text, xalign=0)
                lbl.set_size_request(width, -1)
                lbl.get_style_context().add_class("kacs-muted")
                header.pack_start(lbl, False, False, 0)
            self.partition_list.pack_start(header, False, False, 0)
            for entry in st.plan.entries:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                values = [
                    entry.role.value,
                    entry.action.value,
                    entry.mountpoint or "-",
                    human_size(entry.size_bytes),
                    entry.filesystem or "-",
                    entry.path or "(new)",
                    entry.label or "-",
                ]
                for text, width in zip(values, (100, 90, 100, 100, 100, 140, 140)):
                    lbl = Gtk.Label(label=text, xalign=0)
                    lbl.set_size_request(width, -1)
                    lbl.set_ellipsize(Pango.EllipsizeMode.END)
                    lbl.get_style_context().add_class("kacs-body")
                    row.pack_start(lbl, False, False, 0)
                self.partition_list.pack_start(row, False, False, 0)
            self.partition_error.set_text("")
        else:
            self.partition_error.set_text(st.plan_error or "No valid partition plan.")
        self.partition_list.show_all()

        # Overwrite confirmation is only offered for manual plans that were
        # blocked solely by the protected-OS guard.
        clear_container(self.overwrite_box)
        self.overwrite_check = None
        if st.needs_overwrite_confirmation():
            note = Gtk.Label(
                label="This manual plan formats or deletes an existing operating system or populated EFI partition. "
                "Tick the box to explicitly authorize overwriting it.",
                xalign=0,
            )
            note.set_line_wrap(True)
            note.get_style_context().add_class("kacs-danger")
            check = Gtk.CheckButton(label="I understand this will destroy the existing OS/boot data on the selected partition(s)")
            check.connect("toggled", self._manual_overwrite_toggled)
            self.overwrite_box.pack_start(note, False, False, 0)
            self.overwrite_box.pack_start(check, False, False, 0)
            self.overwrite_check = check
        elif st.mode == InstallationMode.MANUAL and st.allow_os_overwrite and st.plan is not None:
            note = Gtk.Label(
                label="Existing OS/boot overwrite authorization is active for: "
                + ", ".join(o.partition_path for o in st.plan.existing_os if o.partition_path),
                xalign=0,
            )
            note.set_line_wrap(True)
            note.get_style_context().add_class("kacs-warning")
            self.overwrite_box.pack_start(note, False, False, 0)
        self.overwrite_box.show_all()

    def _manual_overwrite_toggled(self, widget: Gtk.CheckButton) -> None:
        st = self.state_wizard
        st.allow_os_overwrite = bool(widget.get_active())
        st.rebuild_plan()
        self._update_partition_view()

    # ------------------------------------------------------------------ page 7
    def _page_user(self) -> Gtk.Widget:
        st = self.state_wizard
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.pack_start(
            make_title(
                "User Account",
                "Create your administrator account. The password is never written to logs or configuration files.",
            ),
            False,
            False,
            0,
        )
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.get_style_context().add_class("kacs-card")
        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        self.fullname_entry = Gtk.Entry()
        self.fullname_entry.set_text(st.full_name or "KACS User")
        self.username_entry = Gtk.Entry()
        self.username_entry.set_text(st.username or "kacsuser")
        self.hostname_entry = Gtk.Entry()
        self.hostname_entry.set_text(st.hostname or "kacs")
        self.password_entry = Gtk.Entry()
        self.password_entry.set_visibility(False)
        self.password_entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        self.confirm_entry = Gtk.Entry()
        self.confirm_entry.set_visibility(False)
        self.confirm_entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        rows = [
            ("Full name", self.fullname_entry),
            ("Username", self.username_entry),
            ("Computer hostname", self.hostname_entry),
            ("Password", self.password_entry),
            ("Confirm password", self.confirm_entry),
        ]
        for idx, (label_text, widget) in enumerate(rows):
            lbl = Gtk.Label(label=label_text, xalign=0)
            lbl.get_style_context().add_class("kacs-body")
            grid.attach(lbl, 0, idx, 1, 1)
            widget.set_hexpand(True)
            widget.set_size_request(360, -1)
            grid.attach(widget, 1, idx, 1, 1)
        card.pack_start(grid, False, False, 0)
        hint = Gtk.Label(
            label="Username: lowercase letters, digits, underscores, hyphens (not 'root' or 'kali'). "
            "Password: at least 8 characters, no colon or newline.",
            xalign=0,
        )
        hint.set_line_wrap(True)
        hint.get_style_context().add_class("kacs-muted")
        card.pack_start(hint, False, False, 0)
        self.user_error = Gtk.Label(label="", xalign=0)
        self.user_error.set_line_wrap(True)
        self.user_error.get_style_context().add_class("kacs-error")
        card.pack_start(self.user_error, False, False, 0)
        page.pack_start(card, False, False, 0)

        def on_next() -> bool:
            try:
                username = self.username_entry.get_text().strip()
                full_name = self.fullname_entry.get_text().strip()
                hostname = self.hostname_entry.get_text().strip()
                password = self.password_entry.get_text()
                confirm = self.confirm_entry.get_text()
                validate_username(username)
                validate_full_name(full_name)
                validate_hostname(hostname)
                validate_password(password, username)
                if password != confirm:
                    raise InstallerError("Passwords do not match")
            except InstallerError as exc:
                self.user_error.set_text(str(exc))
                return False
            st.username = username
            st.full_name = full_name
            st.hostname = hostname
            st.password = password
            self.user_error.set_text("")
            return True

        self._next_handler = on_next
        return page

    # ------------------------------------------------------------------ page 8
    def _page_system(self) -> Gtk.Widget:
        st = self.state_wizard
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.pack_start(
            make_title(
                "System Configuration",
                "Set the timezone and review locale, keyboard and network options for the installed system.",
            ),
            False,
            False,
            0,
        )
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.get_style_context().add_class("kacs-card")
        grid = Gtk.Grid(column_spacing=14, row_spacing=12)

        tz_label = Gtk.Label(label="Timezone", xalign=0)
        tz_combo = Gtk.ComboBoxText()
        self._timezones = COMMON_TIMEZONES
        for idx, tz in enumerate(COMMON_TIMEZONES):
            tz_combo.append(str(idx), tz)
        try:
            tz_combo.set_active(COMMON_TIMEZONES.index(st.timezone))
        except ValueError:
            tz_combo.set_active(0)
        self.timezone_combo = tz_combo

        def tz_changed(widget):
            idx = widget.get_active()
            if 0 <= idx < len(self._timezones):
                st.timezone = self._timezones[idx]

        tz_combo.connect("changed", tz_changed)
        grid.attach(tz_label, 0, 0, 1, 1)
        tz_combo.set_hexpand(True)
        grid.attach(tz_combo, 1, 0, 1, 1)

        locale_label = Gtk.Label(label=f"Locale: {st.locale} ({st.language_name})", xalign=0)
        locale_label.get_style_context().add_class("kacs-body")
        grid.attach(locale_label, 0, 1, 2, 1)
        kb_label = Gtk.Label(
            label=f"Keyboard: {st.keyboard_layout}"
            + (f" ({st.keyboard_variant})" if st.keyboard_variant else ""),
            xalign=0,
        )
        kb_label.get_style_context().add_class("kacs-body")
        grid.attach(kb_label, 0, 2, 2, 1)
        persist = Gtk.CheckButton(
            label="Copy live NetworkManager connection profiles to the installed system"
        )
        persist.set_active(st.persist_network)
        persist.connect("toggled", lambda w: setattr(st, "persist_network", bool(w.get_active())))
        grid.attach(persist, 0, 3, 2, 1)
        card.pack_start(grid, False, False, 0)
        page.pack_start(card, False, False, 0)

        fw = Gtk.Label(
            label=f"Boot mode: {st.firmware.value.upper()}. "
            + (
                "GRUB will be installed to the EFI System Partition with bootloader-id KACS and a UEFI firmware entry. "
                "Existing EFI/BOOT fallback files are never overwritten."
                if st.firmware == FirmwareMode.UEFI
                else "GRUB will be installed with grub-pc (i386-pc) to the target disk's boot area."
            ),
            xalign=0,
        )
        fw.set_line_wrap(True)
        fw.get_style_context().add_class("kacs-muted")
        page.pack_start(fw, False, False, 0)

        self.system_error = Gtk.Label(label="", xalign=0)
        self.system_error.get_style_context().add_class("kacs-error")
        page.pack_start(self.system_error, False, False, 0)

        def on_next() -> bool:
            try:
                validate_timezone(st.timezone)
            except InstallerError as exc:
                self.system_error.set_text(str(exc))
                return False
            self.system_error.set_text("")
            return True

        self._next_handler = on_next
        return page

    def _enter_system(self) -> None:
        st = self.state_wizard
        if hasattr(self, "timezone_combo"):
            try:
                self.timezone_combo.set_active(COMMON_TIMEZONES.index(st.timezone))
            except ValueError:
                self.timezone_combo.set_active(0)

    # ------------------------------------------------------------------ page 9
    def _page_summary(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.pack_start(
            make_title(
                "Summary",
                "Review every setting carefully. The installation starts only after you "
                "type the exact confirmation phrase below.",
            ),
            False,
            False,
            0,
        )
        self.summary_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.pack_start(make_scrolled(self.summary_box), True, True, 0)

        self.phrase_label = Gtk.Label(label="", xalign=0)
        self.phrase_label.set_selectable(True)
        self.phrase_label.get_style_context().add_class("kacs-phrase")
        page.pack_start(self.phrase_label, False, False, 0)
        self.phrase_entry = Gtk.Entry()
        self.phrase_entry.set_placeholder_text("Type the confirmation phrase exactly")
        self.phrase_entry.connect("changed", self._phrase_changed)
        page.pack_start(self.phrase_entry, False, False, 0)
        self.summary_error = Gtk.Label(label="", xalign=0)
        self.summary_error.set_line_wrap(True)
        self.summary_error.get_style_context().add_class("kacs-error")
        page.pack_start(self.summary_error, False, False, 0)
        self.summary_config = None
        self._next_handler = self._start_install_guard
        return page

    def _enter_summary(self) -> None:
        st = self.state_wizard
        clear_container(self.summary_box)
        st.rebuild_plan()
        self.summary_config = None
        self.summary_error.set_text("")
        try:
            config = st.build_config()
            validate_config(config)
        except InstallerError as exc:
            self.summary_error.set_text(str(exc))
            self.phrase_label.set_text("—")
            self.next_button.set_sensitive(False)
            return
        self.summary_config = config
        disk = st.disk()
        phrase = expected_confirmation_phrase(config)
        self.phrase_label.set_text(phrase)
        self.phrase_entry.set_text("")
        self.next_button.set_sensitive(False)

        rows: list[tuple[str, str]] = [
            ("Installation type", MODE_LABELS[config.mode]),
            ("Firmware", config.firmware.value.upper()),
            ("Target disk", f"{disk.path} · {disk.kind.label} · {human_size(disk.size_bytes)} · {disk.model}" if disk else config.disk_path),
            ("User", f"{config.full_name} ({config.username})"),
            ("Hostname", config.hostname),
            ("Locale / language", f"{config.locale} ({config.language_name})"),
            ("Keyboard", config.keyboard_layout + (f"/{config.keyboard_variant}" if config.keyboard_variant else "")),
            ("Timezone", config.timezone),
            ("Network profiles", "Copy live NetworkManager profiles" if config.persist_network else "Do not copy live profiles"),
        ]
        grid = Gtk.Grid(column_spacing=18, row_spacing=6)
        for idx, (k, v) in enumerate(rows):
            key = Gtk.Label(label=k, xalign=0)
            key.get_style_context().add_class("kacs-muted")
            val = Gtk.Label(label=v, xalign=0)
            val.set_line_wrap(True)
            val.set_selectable(True)
            val.get_style_context().add_class("kacs-body")
            grid.attach(key, 0, idx, 1, 1)
            grid.attach(val, 1, idx, 1, 1)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.get_style_context().add_class("kacs-card")
        t = Gtk.Label(label="Installation settings", xalign=0)
        t.get_style_context().add_class("kacs-card-title")
        card.pack_start(t, False, False, 0)
        card.pack_start(grid, False, False, 0)
        self.summary_box.pack_start(card, False, False, 0)

        # Destructive warning.
        if config.mode in (InstallationMode.ERASE_DISK, InstallationMode.USB_INSTALL):
            warn = Gtk.Label(
                label=(
                    f"WARNING: ALL DATA on {config.disk_path} will be PERMANENTLY ERASED. "
                    "This includes every partition, file system and operating system on this disk."
                ),
                xalign=0,
            )
            warn.set_line_wrap(True)
            warn.get_style_context().add_class("kacs-danger")
            self.summary_box.pack_start(warn, False, False, 0)
        elif config.plan.allow_os_overwrite:
            warn = Gtk.Label(
                label="WARNING: This plan formats or deletes an existing operating system / boot partition as explicitly selected.",
                xalign=0,
            )
            warn.set_line_wrap(True)
            warn.get_style_context().add_class("kacs-danger")
            self.summary_box.pack_start(warn, False, False, 0)
        else:
            note = Gtk.Label(
                label="Safe mode: existing partitions not listed as CREATE/DELETE/FORMAT below are preserved and never modified.",
                xalign=0,
            )
            note.set_line_wrap(True)
            note.get_style_context().add_class("kacs-success")
            self.summary_box.pack_start(note, False, False, 0)

        # Partition plan table.
        pcard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        pcard.get_style_context().add_class("kacs-card")
        pt = Gtk.Label(
            label=f"Partition plan on {config.disk_path} ({config.plan.partition_table.upper()}, wipe={config.plan.wipe_disk})",
            xalign=0,
        )
        pt.get_style_context().add_class("kacs-card-title")
        pcard.pack_start(pt, False, False, 0)
        for entry in config.plan.entries:
            line = (
                f"{entry.role.value:9s}  {entry.action.value:8s}  {human_size(entry.size_bytes):>10s}  "
                f"{entry.filesystem or '-':5s}  {entry.mountpoint or '-':10s}  "
                f"{entry.path or '(new)':12s}  {entry.label or '-'}"
            )
            lbl = Gtk.Label(label=line, xalign=0)
            lbl.set_selectable(True)
            lbl.get_style_context().add_class("kacs-monospace")
            pcard.pack_start(lbl, False, False, 0)
        for note_text in config.plan.notes:
            n = Gtk.Label(label=f"• {note_text}", xalign=0)
            n.set_line_wrap(True)
            n.get_style_context().add_class("kacs-muted")
            pcard.pack_start(n, False, False, 0)
        self.summary_box.pack_start(pcard, False, False, 0)

        oses = st.oses_on_disk()
        if oses:
            obox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            obox.get_style_context().add_class("kacs-card")
            ot = Gtk.Label(label="Detected operating systems on target disk", xalign=0)
            ot.get_style_context().add_class("kacs-card-title")
            obox.pack_start(ot, False, False, 0)
            for item in oses:
                preserved = item.partition_path not in {
                    e.path for e in config.plan.entries if e.action in (PartitionAction.FORMAT, PartitionAction.DELETE)
                }
                lbl = Gtk.Label(
                    label=f"{item.name} {item.version} on {item.partition_path} — "
                    + ("preserved; GRUB menu entry will be generated" if preserved else "WILL BE OVERWRITTEN/DELETED"),
                    xalign=0,
                )
                lbl.set_line_wrap(True)
                lbl.get_style_context().add_class("kacs-ok" if preserved else "kacs-error")
                obox.pack_start(lbl, False, False, 0)
            self.summary_box.pack_start(obox, False, False, 0)

        if config.firmware == FirmwareMode.UEFI:
            boot_note = (
                "Bootloader: GRUB UEFI (grub-efi-amd64) will be installed to EFI/KACS on the ESP with a "
                "UEFI NVRAM entry. Existing EFI/BOOT fallback files and other bootloaders are not overwritten."
            )
        else:
            boot_note = "Bootloader: GRUB BIOS (grub-pc/i386-pc) will be written to the target disk boot area."
        bn = Gtk.Label(label=boot_note, xalign=0)
        bn.set_line_wrap(True)
        bn.get_style_context().add_class("kacs-muted")
        self.summary_box.pack_start(bn, False, False, 0)
        self.summary_box.show_all()

    def _phrase_changed(self, entry: Gtk.Entry) -> None:
        if self.summary_config is None:
            self.next_button.set_sensitive(False)
            return
        expected = expected_confirmation_phrase(self.summary_config)
        self.next_button.set_sensitive(entry.get_text().strip() == expected)
        self.summary_error.set_text("")

    def _start_install_guard(self) -> bool:
        st = self.state_wizard
        if self.summary_config is None:
            return False
        phrase = self.phrase_entry.get_text().strip()
        try:
            validate_config(self.summary_config)
            authorization = authorize(self.summary_config, phrase)
        except InstallerError as exc:
            self.summary_error.set_text(str(exc))
            return False
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            self.summary_error.set_text(
                "The installer must run as root to modify disks. Restart it from the live session with administrator rights."
            )
            return False
        self.install_config = self.summary_config
        self.install_authorization = authorization
        self.install_result = None
        self._start_install()
        return True

    # ------------------------------------------------------------------ page 10
    def _page_progress(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.pack_start(
            make_title(
                "Installing KACS OS",
                "Do not power off or remove the installation medium. Progress and verification "
                "results are recorded in the installation log.",
            ),
            False,
            False,
            0,
        )
        self.progress_stage = Gtk.Label(label="Preparing installation…", xalign=0)
        self.progress_stage.get_style_context().add_class("kacs-card-title")
        page.pack_start(self.progress_stage, False, False, 0)
        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.set_show_text(True)
        self.progress_bar.set_text("0%")
        page.pack_start(self.progress_bar, False, False, 0)
        self.progress_message = Gtk.Label(label="", xalign=0)
        self.progress_message.set_line_wrap(True)
        self.progress_message.get_style_context().add_class("kacs-muted")
        page.pack_start(self.progress_message, False, False, 0)
        self.progress_log = Gtk.TextView()
        self.progress_log.set_editable(False)
        self.progress_log.set_cursor_visible(False)
        self.progress_log.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.progress_log.get_style_context().add_class("kacs-log")
        sw = make_scrolled(self.progress_log)
        page.pack_start(sw, True, True, 0)
        self.cancel_button = Gtk.Button(label="Cancel installation")
        self.cancel_button.set_halign(Gtk.Align.START)
        self.cancel_button.connect("clicked", self._ask_cancel)
        page.pack_start(self.cancel_button, False, False, 0)
        return page

    def _append_progress_log(self, text: str) -> None:
        if not hasattr(self, "progress_log"):
            return
        buf = self.progress_log.get_buffer()
        buf.insert(buf.get_end_iter(), text + "\n")
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        self.progress_log.scroll_mark_onscreen(mark)

    def _start_install(self) -> None:
        self.cancel_event = threading.Event()
        self.install_result = None
        self._ensure_page(10)
        self.progress_bar.set_fraction(0.0)
        self.progress_bar.set_text("0%")
        self.progress_stage.set_text("Starting…")
        self.progress_message.set_text("")
        self.progress_log.get_buffer().set_text("")
        self.cancel_button.set_sensitive(True)
        self.set_step(10)
        config = self.install_config
        auth = self.install_authorization

        def on_progress(event: ProgressEvent) -> None:
            GLib.idle_add(self._progress_ui, event)

        def worker() -> None:
            try:
                logger = InstallLogger("/var/log/kacs-installer.log")
            except OSError:
                logger = InstallLogger("/tmp/kacs-installer.log")
            logger.register_secret(config.password)
            self.logger = logger
            try:
                runner = CommandRunner(logger)
                discovery = Discovery(
                    runner,
                    logger,
                    include_os=True,
                    os_prober=shutil.which("os-prober") is not None,
                )
                engine = InstallerEngine(runner, logger, discovery=discovery)
                result = engine.install(
                    config,
                    auth,
                    cancel_event=self.cancel_event,
                    progress_callback=on_progress,
                )
            except Exception as exc:  # defensive safety net
                result = InstallResult(success=False, error=f"{type(exc).__name__}: {exc}")
            finally:
                try:
                    lines = list(getattr(logger, "lines", []))
                except Exception:
                    lines = []
                try:
                    logger.close()
                except Exception:
                    pass
                GLib.idle_add(self._install_finished, result, lines)

        self.install_thread = threading.Thread(target=worker, daemon=True)
        self.install_thread.start()

    def _progress_ui(self, event: ProgressEvent) -> bool:
        pct = max(0.0, min(100.0, float(event.overall_percent)))
        self.progress_bar.set_fraction(pct / 100.0)
        self.progress_bar.set_text(f"{pct:.0f}%")
        if event.status == "start" or event.stage not in ("validate",):
            self.progress_stage.set_text(f"{event.stage.replace('_', ' ').title()} — {event.message}")
        self.progress_message.set_text(event.message)
        if event.status in ("error", "cancelled") or event.status == "done":
            self._append_progress_log(f"[{pct:5.1f}%] {event.stage}: {event.message}")
        return False

    def _ask_cancel(self, _button) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Cancel the installation?",
        )
        dialog.format_secondary_text(
            "The installer stops at the next safe command boundary. Any partitions already "
            "modified or files already written will remain on the target disk and a new "
            "installation attempt may be required."
        )
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            self.cancel_event.set()
            self.cancel_button.set_sensitive(False)
            self.progress_message.set_text("Cancellation requested; finishing the current safe step…")
            self._append_progress_log("Cancellation requested by user.")

    def _install_finished(self, result: InstallResult, log_lines: list[str]) -> bool:
        self.install_result = result
        if not hasattr(self, "progress_log"):
            pass
        else:
            self._append_progress_log("")
            self._append_progress_log("— Installation log tail —")
            for line in log_lines[-80:]:
                self._append_progress_log(line)
        if result.success:
            self.progress_bar.set_fraction(1.0)
            self.progress_bar.set_text("100%")
            self.progress_stage.set_text("Installation complete")
        else:
            self.progress_stage.set_text("Installation failed" if not result.cancelled else "Installation cancelled")
        self.cancel_button.set_sensitive(False)
        # Rebuild Complete page with the new result.
        old = self._built.pop(11, None)
        if old is not None:
            self.stack.remove(old)
            old.destroy()
        new = self._page_builders[11]()
        self._built[11] = new
        self.stack.add_named(new, "step11")
        new.show_all()
        self.set_step(11)
        return False

    # ------------------------------------------------------------------ page 11
    def _page_complete(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        result = self.install_result
        if result is None:
            page.pack_start(make_title("Installation status", "No installation has been run yet."), False, False, 0)
            return page
        if result.success:
            page.pack_start(make_title("Installation Complete", "KACS OS has been installed and verified. Review the checks below, then reboot."), False, False, 0)
            banner = Gtk.Label(label="✓ Installation completed successfully. You may remove the live medium and reboot into KACS OS.", xalign=0)
            banner.set_line_wrap(True)
            banner.get_style_context().add_class("kacs-success")
        elif result.cancelled:
            page.pack_start(make_title("Installation Cancelled", "The installation was cancelled before completion. The target disk may be partially modified."), False, False, 0)
            banner = Gtk.Label(label=f"Cancelled: {result.error}", xalign=0)
            banner.set_line_wrap(True)
            banner.get_style_context().add_class("kacs-warning")
        else:
            page.pack_start(make_title("Installation Failed", "The installation did not complete. The log below records the failing stage."), False, False, 0)
            banner = Gtk.Label(label=f"Error: {result.error}", xalign=0)
            banner.set_line_wrap(True)
            banner.get_style_context().add_class("kacs-danger")
        page.pack_start(banner, False, False, 0)

        info = Gtk.Label(
            label=f"Duration: {result.duration_s:.1f}s   ·   Log file: {result.log_path or 'not recorded'}",
            xalign=0,
        )
        info.set_line_wrap(True)
        info.set_selectable(True)
        info.get_style_context().add_class("kacs-muted")
        page.pack_start(info, False, False, 0)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.get_style_context().add_class("kacs-card")
        title = Gtk.Label(label="Verification checks", xalign=0)
        title.get_style_context().add_class("kacs-card-title")
        box.pack_start(title, False, False, 0)
        report = result.verification
        if report is None:
            none = Gtk.Label(label="No verification report is available (installation did not reach verification).", xalign=0)
            none.set_line_wrap(True)
            none.get_style_context().add_class("kacs-muted")
            box.pack_start(none, False, False, 0)
        else:
            for check in report.checks:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                mark = Gtk.Label(label="PASS" if check.ok else "FAIL")
                mark.get_style_context().add_class("kacs-ok" if check.ok else "kacs-error")
                name = Gtk.Label(label=f"{check.name}: {check.detail}", xalign=0)
                name.set_line_wrap(True)
                name.set_selectable(True)
                name.get_style_context().add_class("kacs-body")
                row.pack_start(mark, False, False, 0)
                row.pack_start(name, True, True, 0)
                box.pack_start(row, False, False, 0)
        page.pack_start(make_scrolled(box), True, True, 0)

        if not result.success:
            retry = Gtk.Button(label="Close installer")
            retry.set_halign(Gtk.Align.START)
            retry.connect("clicked", lambda *_: self.destroy())
            page.pack_start(retry, False, False, 0)
        return page

    def _enter_complete(self) -> None:
        result = self.install_result
        if result is not None and result.success:
            self.next_button.set_label("Continue to reboot")
            self.next_button.set_sensitive(True)
            self.next_button.set_visible(True)
        else:
            self.next_button.set_visible(False)

    # ------------------------------------------------------------------ page 12
    def _page_reboot(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.pack_start(
            make_title(
                "Reboot",
                "The installation is complete. Remove the installation medium before the system restarts.",
            ),
            False,
            False,
            0,
        )
        result = self.install_result
        if result is not None and result.success:
            summary = Gtk.Label(
                label=(
                    f"KACS OS was installed to {self.state_wizard.disk_path or 'the selected disk'} "
                    f"and passed {len(result.verification.checks) if result.verification else 0} verification checks.\n"
                    "On first boot, log in with the user account you created. GRUB will offer KACS OS "
                    "and any preserved operating systems detected by os-prober."
                ),
                xalign=0,
            )
            summary.set_line_wrap(True)
            summary.get_style_context().add_class("kacs-card")
            page.pack_start(summary, False, False, 0)
            button_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            reboot = Gtk.Button(label="Reboot Now")
            reboot.get_style_context().add_class("kacs-primary")
            reboot.connect("clicked", self._reboot_now)
            exit_btn = Gtk.Button(label="Exit Installer")
            exit_btn.connect("clicked", lambda *_: self.destroy())
            button_row.pack_start(reboot, False, False, 0)
            button_row.pack_start(exit_btn, False, False, 0)
            page.pack_start(button_row, False, False, 0)
            self.reboot_error = Gtk.Label(label="", xalign=0)
            self.reboot_error.get_style_context().add_class("kacs-error")
            page.pack_start(self.reboot_error, False, False, 0)
        else:
            label = Gtk.Label(
                label="An installation must complete successfully before the system can be rebooted into it.",
                xalign=0,
            )
            label.set_line_wrap(True)
            label.get_style_context().add_class("kacs-warning")
            page.pack_start(label, False, False, 0)
            close = Gtk.Button(label="Close installer")
            close.set_halign(Gtk.Align.START)
            close.connect("clicked", lambda *_: self.destroy())
            page.pack_start(close, False, False, 0)
        return page

    def _reboot_now(self, _button) -> None:
        self.set_step(12)
        try:
            command = ["systemctl", "reboot"] if shutil.which("systemctl") else ["reboot"]
            subprocess.Popen(command)
        except Exception as exc:
            if hasattr(self, "reboot_error"):
                self.reboot_error.set_text(f"Could not reboot automatically: {exc}. Reboot manually.")
        else:
            GLib.timeout_add(1200, Gtk.main_quit)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    self_test = "--self-test" in argv
    fullscreen = "--fullscreen" in argv
    if "--version" in argv:
        print(f"KACS OS installer {__version__}")
        return 0
    if "--help" in argv:
        print(
            "Usage: kacs-installer-gui [--fullscreen] [--self-test] [--version]\n"
            "Graphical 13-step KACS OS installer. Destructive disk operations require\n"
            "typing the exact confirmation phrase on the Summary page."
        )
        return 0
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        # Discovery works unprivileged; the warning is shown on the Summary page.
        pass
    wizard = InstallerWizard(self_test=self_test, fullscreen=fullscreen)
    wizard.connect("destroy", Gtk.main_quit)
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
