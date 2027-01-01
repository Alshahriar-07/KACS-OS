#!/bin/bash
# KACS OS STEP 05 desktop experience build wrapper for Kali Live Build.
# Run as root inside the isolated WSL2 Kali build environment:
#   bash /mnt/d/KACS\ OS/os/live-build/build-kacs.sh
#
# This script:
#   1. Verifies/checks out the pinned kali-live upstream commit.
#   2. Works in a fresh copy under /root/kacs (native ext4, not DrvFs).
#   3. Overlays the KACS variant, boot configs, Plymouth theme, installer,
#      Kali XFCE package list and unmodified assets (wallpapers included for
#      later KACS rebranding).
#   4. Patches ISO metadata / removes the upstream debian-installer stage (KACS
#      ships its own graphical installer under installer/kacs_installer).
#   5. Runs Kali's ./build.sh against the pinned kali-last-snapshot branch.
#   6. Copies ISO, logs, checksums, config snapshot and package manifest to build/output.

set -euo pipefail

KALI_LIVE_URL="${KALI_LIVE_URL:-https://gitlab.com/kalilinux/build-scripts/kali-live.git}"
KALI_LIVE_COMMIT="${KALI_LIVE_COMMIT:-adb2e38941662f105b57134e0155ec468da294ad}"
KALI_BRANCH="${KALI_BRANCH:-kali-last-snapshot}"
KALI_ARCH="${KALI_ARCH:-amd64}"
KACS_VARIANT="${KACS_VARIANT:-kacs}"
KACS_VERSION="${KACS_VERSION:-2026.4-step05-desktop}"
KACS_HOSTNAME="${KACS_HOSTNAME:-kacs}"
BUILD_MIRROR="${BUILD_MIRROR:-http://http.kali.org/kali}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
ASSETS_DIR="$REPO_DIR/Assest"
OUT_REPO="${KACS_OUT:-$REPO_DIR/build/output}"

MIRROR="${KACS_WSL_MIRROR:-/root/kacs/kali-live}"
WORK_ROOT="${KACS_WSL_WORK_ROOT:-/root/kacs/work}"
WORK_DIR="$WORK_ROOT/kali-live"
OUT_WSL="${KACS_WSL_OUT:-/root/kacs/output}"
TMP_DIR="$(mktemp -d /root/kacs/tmp.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT

log() { printf '[kacs-build] %s\n' "$*"; }
die() { printf '[kacs-build] ERROR: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run this script as root inside the WSL2 Kali build distro."
[ "$(uname -s)" = "Linux" ] || die "This script must run inside Linux (WSL2 Kali)."
for tool in git lb convert xorriso chroot sha256sum; do
  command -v "$tool" >/dev/null 2>&1 || die "Required build tool not found: $tool"
done
for path in \
  "$ASSETS_DIR/Boot/Bootpage.jpeg" \
  "$ASSETS_DIR/Boot/grub-background.jpeg" \
  "$ASSETS_DIR/Wallpaper/Default.jpeg" \
  "$ASSETS_DIR/icon.png" \
  "$REPO_DIR/os/live-build/kali-config/variant-kacs" \
  "$REPO_DIR/os/live-build/kali-config/variant-kacs/includes.chroot/usr/share/themes/KACS-Dark/gtk-3.0/gtk.css" \
  "$REPO_DIR/os/live-build/kali-config/variant-kacs/includes.chroot/usr/share/icons/KACS/index.theme" \
  "$REPO_DIR/os/live-build/kali-config/variant-kacs/includes.chroot/etc/xdg/xfce4/panel/default.xml" \
  "$REPO_DIR/os/live-build/kali-config/variant-kacs/includes.chroot/etc/lightdm/lightdm-gtk-greeter.conf" \
  "$REPO_DIR/installer/kacs_installer/__init__.py" \
  "$REPO_DIR/installer/kacs_installer/ui/app.py" \
  "$REPO_DIR/boot/grub" \
  "$REPO_DIR/boot/plymouth" \
  "$REPO_DIR/boot/syslinux"; do
  [ -e "$path" ] || die "Missing KACS source input: $path"
done
[[ "$KACS_VERSION" =~ ^[A-Za-z0-9._-]+$ ]] || die "Unsafe KACS_VERSION: $KACS_VERSION"

mkdir -p "$OUT_REPO" "$OUT_WSL" "$WORK_ROOT" "$(dirname "$MIRROR")"

hash_assets() {
  ( cd "$ASSETS_DIR" && find . -type f -print0 | sort -z | xargs -0 sha256sum )
}

hash_assets > "$OUT_REPO/asset-hashes-before.txt"

log "Pinned kali-live upstream: $KALI_LIVE_URL @ $KALI_LIVE_COMMIT"
if [ ! -d "$MIRROR/.git" ]; then
  log "Cloning kali-live mirror into $MIRROR"
  git clone "$KALI_LIVE_URL" "$MIRROR"
fi
if ! git -C "$MIRROR" cat-file -e "${KALI_LIVE_COMMIT}^{commit}" 2>/dev/null; then
  log "Fetching pinned commit from origin"
  git -C "$MIRROR" fetch --tags --force origin
fi
git -C "$MIRROR" cat-file -e "${KALI_LIVE_COMMIT}^{commit}" 2>/dev/null \
  || die "Pinned commit $KALI_LIVE_COMMIT is not available in $MIRROR"
git -C "$MIRROR" checkout --force "$KALI_LIVE_COMMIT" >/dev/null
git -C "$MIRROR" reset --hard "$KALI_LIVE_COMMIT" >/dev/null
git -C "$MIRROR" clean -fdx >/dev/null
UPSTREAM_HEAD="$(git -C "$MIRROR" rev-parse HEAD)"
[ "$UPSTREAM_HEAD" = "$KALI_LIVE_COMMIT" ] || die "Mirror HEAD mismatch: $UPSTREAM_HEAD"
UPSTREAM_TAG="$(git -C "$MIRROR" describe --tags --exact-match HEAD 2>/dev/null || echo 'no-exact-tag')"

log "Creating fresh build worktree copy at $WORK_DIR"
rm -rf "$WORK_DIR"
cp -a "$MIRROR" "$WORK_DIR"

log "Applying KACS auto/config overrides in the worktree"
CONFIG="$WORK_DIR/auto/config"
sed -i 's|--iso-application "Kali Linux"|--iso-application "KACS OS"|' "$CONFIG"
sed -i 's|--iso-publisher "Kali"|--iso-publisher "KACS OS project"|' "$CONFIG"
sed -i 's|--iso-volume "Kali Live"|--iso-volume "KACS_OS"|' "$CONFIG"
sed -i 's|lb_opts+=(--debian-installer live)|lb_opts+=(--debian-installer none)|' "$CONFIG"
grep -Fq -- '--iso-application "KACS OS"' "$CONFIG" || die "Failed to set ISO application"
grep -Fq -- '--iso-publisher "KACS OS project"' "$CONFIG" || die "Failed to set ISO publisher"
grep -Fq -- '--iso-volume "KACS_OS"' "$CONFIG" || die "Failed to set ISO volume"
grep -Fq -- 'lb_opts+=(--debian-installer none)' "$CONFIG" || die "Failed to disable installer stage"

VARIANT_DIR="$WORK_DIR/kali-config/variant-$KACS_VARIANT"
log "Installing KACS variant overlay: variant-$KACS_VARIANT"
rm -rf "$VARIANT_DIR"
mkdir -p "$VARIANT_DIR"
cp -a "$REPO_DIR/os/live-build/kali-config/variant-kacs/." "$VARIANT_DIR/"

GRUB_DEST="$VARIANT_DIR/bootloaders/grub-pc"
mkdir -p "$GRUB_DEST/theme"
cp "$REPO_DIR/boot/grub/config.cfg" "$GRUB_DEST/config.cfg"
cp "$REPO_DIR/boot/grub/grub.cfg" "$GRUB_DEST/grub.cfg"
cp "$REPO_DIR/boot/grub/theme.cfg" "$GRUB_DEST/theme.cfg"
cp "$REPO_DIR/boot/grub/theme/theme.txt" "$GRUB_DEST/theme/theme.txt"
cp "$REPO_DIR/boot/grub/theme/theme-fallback.txt" "$GRUB_DEST/theme/theme-fallback.txt"

SYSLINUX_DEST="$VARIANT_DIR/bootloaders/syslinux_common"
mkdir -p "$SYSLINUX_DEST"
cp "$REPO_DIR/boot/syslinux/menu.cfg" "$SYSLINUX_DEST/menu.cfg"
cp "$REPO_DIR/boot/syslinux/live.cfg.in" "$SYSLINUX_DEST/live.cfg.in"

# Copy original assets without modification. Exact original copies are shipped
# for GRUB background, Plymouth source image, icon and provenance copies.
log "Copying original KACS assets (unmodified) and generating derived images"
cp "$ASSETS_DIR/Boot/grub-background.jpeg" "$GRUB_DEST/grub-background.jpeg"

ASSET_INCLUDE="$VARIANT_DIR/includes.chroot/usr/share/kacs/assets"
mkdir -p "$ASSET_INCLUDE"
cp "$ASSETS_DIR/Boot/Bootpage.jpeg" "$ASSET_INCLUDE/bootpage.jpeg"
cp "$ASSETS_DIR/icon.png" "$ASSET_INCLUDE/icon.png"
# Copy wallpapers byte-for-byte. Default.jpeg is referenced by the STEP 05
# desktop and LightDM configs; the staged alternatives remain available.
WALLPAPER_INCLUDE="$ASSET_INCLUDE/wallpapers"
mkdir -p "$WALLPAPER_INCLUDE"
cp "$ASSETS_DIR"/Wallpaper/*.jpeg "$WALLPAPER_INCLUDE"/

ICON_DEST="$VARIANT_DIR/includes.chroot/usr/share/icons/hicolor/1024x1024/apps"
mkdir -p "$ICON_DEST"
cp "$ASSETS_DIR/icon.png" "$ICON_DEST/kacs.png"

PLY_DEST="$VARIANT_DIR/includes.chroot/usr/share/plymouth/themes/kacs"
mkdir -p "$PLY_DEST"
cp "$REPO_DIR/boot/plymouth/kacs.plymouth" "$PLY_DEST/kacs.plymouth"
cp "$REPO_DIR/boot/plymouth/kacs.script" "$PLY_DEST/kacs.script"
convert "$ASSETS_DIR/Boot/Bootpage.jpeg" "$PLY_DEST/bootpage.png"

# STEP 04: KACS graphical installer backend/UI and installed-system GRUB theme.
log "Copying KACS installer package and installed-system GRUB theme"
INSTALLER_PY_DEST="$VARIANT_DIR/includes.chroot/usr/lib/python3/dist-packages"
mkdir -p "$INSTALLER_PY_DEST"
rm -rf "$INSTALLER_PY_DEST/kacs_installer"
cp -a "$REPO_DIR/installer/kacs_installer" "$INSTALLER_PY_DEST/kacs_installer"
find "$INSTALLER_PY_DEST/kacs_installer" -type d -name '__pycache__' -prune -exec rm -rf {} +
find "$INSTALLER_PY_DEST/kacs_installer" -type f -name '*.pyc' -delete

GRUB_THEME_INSTALL="$VARIANT_DIR/includes.chroot/usr/share/kacs/grub"
mkdir -p "$GRUB_THEME_INSTALL"
cp "$REPO_DIR/boot/grub/theme/theme.txt" "$GRUB_THEME_INSTALL/theme.txt"
if [ -f "$REPO_DIR/boot/grub/theme/theme-fallback.txt" ]; then
  cp "$REPO_DIR/boot/grub/theme/theme-fallback.txt" "$GRUB_THEME_INSTALL/theme-fallback.txt"
fi
cp "$ASSETS_DIR/Boot/grub-background.jpeg" "$GRUB_THEME_INSTALL/grub-background.jpeg"

ISOLINUX_DEST="$VARIANT_DIR/includes.binary/isolinux"
mkdir -p "$ISOLINUX_DEST"
convert "$ASSETS_DIR/Boot/grub-background.jpeg" "$ISOLINUX_DEST/splash.png"

find "$VARIANT_DIR/hooks" -type f -name '*.chroot' -exec chmod +x {} \;

# Preserve the KACS build inputs before lb build/clean removes generated config.
cp "$CONFIG" "$OUT_REPO/auto-config-${KACS_VERSION}.txt"
tar -C "$WORK_DIR" -czf "$OUT_REPO/kacs-live-build-config-${KACS_VERSION}.tar.gz" \
  auto/config kali-config/variant-kacs

log "Starting Kali Live Build: branch=$KALI_BRANCH arch=$KALI_ARCH variant=$KACS_VARIANT version=$KACS_VERSION"
cd "$WORK_DIR"
./build.sh \
  --arch "$KALI_ARCH" \
  --branch "$KALI_BRANCH" \
  --variant "$KACS_VARIANT" \
  --version "$KACS_VERSION" \
  --hostname "$KACS_HOSTNAME" \
  --mirror "$BUILD_MIRROR" \
  --output "$OUT_WSL"

ISO_NAME="kali-linux-${KACS_VERSION}-live-${KACS_VARIANT}-${KALI_ARCH}.iso"
ISO_WSL="$OUT_WSL/$ISO_NAME"
[ -f "$ISO_WSL" ] || die "Build finished but expected ISO not found: $ISO_WSL"

log "Copying ISO and build artifacts to ignored repo output: $OUT_REPO"
cp -f "$ISO_WSL" "$OUT_REPO/$ISO_NAME"
cp -f "$ISO_WSL.log" "$OUT_REPO/$ISO_NAME.log"
cp -f "$ISO_WSL.sha512sum" "$OUT_REPO/$ISO_NAME.sha512sum"
( cd "$OUT_REPO" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256" && wc -c "$ISO_NAME" > "$ISO_NAME.size" )

log "Collecting ISO contents listing and package manifest"
xorriso -indev "$OUT_REPO/$ISO_NAME" -find / -exec lsdl 2>/dev/null \
  > "$OUT_REPO/iso-contents-${KACS_VERSION}.txt" || true

MANIFEST="$OUT_REPO/package-manifest-${KACS_VERSION}.tsv"
QUERY_ROOT="$WORK_DIR/chroot"
if [ -d "$WORK_DIR/chroot" ]; then
  chroot "$QUERY_ROOT" dpkg-query \
    -W -f='${Package}\t${Version}\t${Section}\t${binary:Summary}\n' \
    | LC_ALL=C sort > "$MANIFEST" || true
fi
if [ ! -s "$MANIFEST" ]; then
  log "Chroot not available; extracting filesystem.squashfs from ISO for manifest"
  xorriso -osirrox on -indev "$OUT_REPO/$ISO_NAME" -extract /live/filesystem.squashfs "$TMP_DIR/filesystem.squashfs" >/dev/null 2>&1 \
    || die "Could not extract /live/filesystem.squashfs"
  if command -v unsquashfs >/dev/null 2>&1; then
    unsquashfs -d "$TMP_DIR/rootfs" "$TMP_DIR/filesystem.squashfs" >/dev/null 2>&1 \
      || die "Could not unsquashfs filesystem.squashfs"
    QUERY_ROOT="$TMP_DIR/rootfs"
    chroot "$QUERY_ROOT" dpkg-query \
      -W -f='${Package}\t${Version}\t${Section}\t${binary:Summary}\n' \
      | LC_ALL=C sort > "$MANIFEST" || die "Could not query package manifest from extracted rootfs"
  else
    die "unsquashfs is not installed and chroot was not available"
  fi
fi

KERNEL_PKG="$(chroot "$QUERY_ROOT" dpkg-query -W -f='${Package} ${Version}\n' 'linux-image-amd64' 2>/dev/null | head -1 || true)"
KERNEL_FILE="$(chroot "$QUERY_ROOT" sh -c 'ls -1 /boot/vmlinuz-* 2>/dev/null | head -1' || true)"
LIVE_BUILD_VER="$(dpkg-query -W -f='${Version}' live-build 2>/dev/null || true)"
WSL_OS="$(uname -sr)"
WSL_DISTRO="$(grep -E '^PRETTY_NAME=' /etc/os-release | cut -d= -f2- | tr -d '\"')"
BUILD_DATE_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
ISO_SIZE_BYTES="$(stat -c %s "$OUT_REPO/$ISO_NAME")"
ISO_SHA256="$(cd "$OUT_REPO" && sha256sum "$ISO_NAME" | awk '{print $1}')"
ISO_SHA512="$(cd "$OUT_REPO" && sha512sum "$ISO_NAME" | awk '{print $1}')"
PACKAGE_COUNT="$(wc -l < "$MANIFEST" | tr -d ' ')"

cat > "$OUT_REPO/BUILD_INFO.txt" <<EOF
KACS OS STEP 05 desktop experience build provenance
===========================================================
Build date (UTC): $BUILD_DATE_UTC
ISO filename: $ISO_NAME
ISO size (bytes): $ISO_SIZE_BYTES
ISO SHA-256: $ISO_SHA256
ISO SHA-512: $ISO_SHA512

Kali base branch: $KALI_BRANCH
Kali mirror: $BUILD_MIRROR
Build mirror: $BUILD_MIRROR
Kali live-build upstream: $KALI_LIVE_URL
Kali live-build commit: $KALI_LIVE_COMMIT
Kali live-build exact tag: $UPSTREAM_TAG
Debian live-build version: $LIVE_BUILD_VER
Architecture: $KALI_ARCH
Variant: $KACS_VARIANT
Hostname: $KACS_HOSTNAME
Kernel package: $KERNEL_PKG
Kernel image in chroot: $KERNEL_FILE
Build environment: $WSL_DISTRO ($WSL_OS)
Installed package count in manifest: $PACKAGE_COUNT

Build command (in fresh worktree):
./build.sh --arch $KALI_ARCH --branch $KALI_BRANCH --variant $KACS_VARIANT --version $KACS_VERSION --hostname $KACS_HOSTNAME --mirror $BUILD_MIRROR --output $OUT_WSL

Scope limitations: STEP 05 adds the KACS desktop experience on the existing
Kali XFCE foundation (KACS-Dark theme, KACS icon theme with inherited authentic
application icons, Default.jpeg wallpaper, attached right-edge vertical panel,
Whisker launcher, KACS shortcuts, Qt/QTerminal palette and LightDM branding).
The STEP 04 graphical installer, dual-boot detection and Kali XFCE foundation
remain included. Blur/picom effects are not enabled by default; no new desktop
packages were added. Secure Boot, automatic partition resizing, physical
hardware validation, AI runtime and AI model artifacts are not included.
EOF

hash_assets > "$OUT_REPO/asset-hashes-after.txt"
if ! diff -u "$OUT_REPO/asset-hashes-before.txt" "$OUT_REPO/asset-hashes-after.txt" >/dev/null; then
  die "Original asset hashes changed during build!"
fi

log "Build complete."
log "ISO: $OUT_REPO/$ISO_NAME"
log "Size: $ISO_SIZE_BYTES bytes"
log "SHA-256: $ISO_SHA256"
log "Packages in manifest: $PACKAGE_COUNT"
log "Kernel: $KERNEL_PKG ($KERNEL_FILE)"
