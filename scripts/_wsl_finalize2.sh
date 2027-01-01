#!/bin/bash
set -euo pipefail
REPO="/mnt/d/KACS OS"
OUT="$REPO/build/output"
WSL_OUT="/root/kacs/output"
ISO_NAME="kali-linux-2026.4-step02-live-kacs-amd64.iso"
ISO="$OUT/$ISO_NAME"
ROOTFS="/root/kacs/finalize/rootfs"
MANIFEST="$OUT/package-manifest-2026.4-step02.tsv"

val() { awk -F'\t' -v p="$1" '$1==p {printf "%s=%s", $1, $2; exit}' "$MANIFEST"; }
KERNEL_PKG="$(chroot "$ROOTFS" dpkg-query -W -f='${Package} ${Version}\n' linux-image-amd64 linux-binary-7.2.15+kali-amd64 2>/dev/null | tr '\n' ';' || true)"
KERNEL_FILE="$(chroot "$ROOTFS" sh -c 'ls -1 /boot/vmlinuz-* 2>/dev/null | head -1' || true)"
LIVE_BUILD_VER="$(dpkg-query -W -f='${Version}' live-build 2>/dev/null || true)"
WSL_DISTRO="$(grep -E '^PRETTY_NAME=' /etc/os-release | cut -d= -f2- | tr -d '\"')"
WSL_OS="$(uname -sr)"
BUILD_DATE_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
ISO_SIZE_BYTES="$(stat -c %s "$ISO")"
ISO_SHA256="$(sha256sum "$ISO" | awk '{print $1}')"
ISO_SHA512="$(sha512sum "$ISO" | awk '{print $1}')"
PACKAGE_COUNT="$(wc -l < "$MANIFEST" | tr -d ' ')"
KERNEL_PACKAGES="$(grep -E '^(linux-image-amd64|linux-binary-7\.2\.15|linux-modules-7\.2\.15|linux-image-7\.2\.15)\b' "$MANIFEST" | awk -F'\t' '{printf "%s=%s; ", $1, $2}')"
LIVE_PACKAGES="$(grep -E '^(live-boot|live-config|live-config-systemd|live-tools)\b' "$MANIFEST" | awk -F'\t' '{printf "%s=%s; ", $1, $2}')"
SYSTEMD="$(val systemd)"
NM="$(val network-manager)"
PLY="$(val plymouth)"
FW="$(val kali-linux-firmware)"

cat > "$OUT/BUILD_INFO.txt" <<EOF
KACS OS STEP 02 build provenance
================================
Build completed (UTC): $BUILD_DATE_UTC
ISO filename: $ISO_NAME
ISO size (bytes): $ISO_SIZE_BYTES
ISO SHA-256: $ISO_SHA256
ISO SHA-512: $ISO_SHA512

Kali base branch: kali-last-snapshot
Kali mirror: http://http.kali.org/kali
Kali live-build upstream: https://gitlab.com/kalilinux/build-scripts/kali-live.git
Kali live-build commit: adb2e38941662f105b57134e0155ec468da294ad
Kali live-build exact tag: 2026.3
Debian live-build version: $LIVE_BUILD_VER
Architecture: amd64
Variant: kacs
Hostname: kacs
Kernel packages: $KERNEL_PKG
Kernel image in rootfs: $KERNEL_FILE
Build environment: $WSL_DISTRO ($WSL_OS)
Installed package count in manifest: $PACKAGE_COUNT
Package manifest: package-manifest-2026.4-step02.tsv
Config snapshot: kacs-live-build-config-2026.4-step02.tar.gz, auto-config-2026.4-step02.txt
Logs: kali-linux-2026.4-step02-live-kacs-amd64.iso.log, build-console.log, build-attempt1-interrupted.log

Scope limitations: Live prototype only. No persistence, installer, desktop shell,
AI runtime or AI model artifacts are implemented in this build.
EOF

( cd "$REPO/Assest" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) > "$OUT/asset-hashes-after.txt"
diff -u "$OUT/asset-hashes-before.txt" "$OUT/asset-hashes-after.txt"
echo "BUILD_DATE_UTC=$BUILD_DATE_UTC"
echo "ISO_SIZE_BYTES=$ISO_SIZE_BYTES"
echo "ISO_SHA256=$ISO_SHA256"
echo "ISO_SHA512=$ISO_SHA512"
echo "PACKAGE_COUNT=$PACKAGE_COUNT"
echo "KERNEL_PKG=$KERNEL_PKG"
echo "KERNEL_FILE=$KERNEL_FILE"
echo "KERNEL_PACKAGES=$KERNEL_PACKAGES"
echo "LIVE_PACKAGES=$LIVE_PACKAGES"
echo "SYSTEMD=$SYSTEMD"
echo "NM=$NM"
echo "PLY=$PLY"
echo "FW=$FW"
