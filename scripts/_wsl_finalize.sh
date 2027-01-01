#!/bin/bash
set -euo pipefail
REPO="/mnt/d/KACS OS"
OUT="$REPO/build/output"
WSL_OUT="/root/kacs/output"
WORK="/root/kacs/work/kali-live"
ISO_NAME="kali-linux-2026.4-step02-live-kacs-amd64.iso"
ISO_WSL="$WSL_OUT/$ISO_NAME"
ISO="$OUT/$ISO_NAME"

cp -f "$ISO_WSL" "$ISO"
cp -f "$ISO_WSL.log" "$OUT/$ISO_NAME.log"
cp -f "$ISO_WSL.sha512sum" "$OUT/$ISO_NAME.sha512sum"
( cd "$OUT" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256" && wc -c "$ISO_NAME" > "$ISO_NAME.size" )

cp -f "$WORK/auto/config" "$OUT/auto-config-2026.4-step02.txt"
tar -C "$WORK" -czf "$OUT/kacs-live-build-config-2026.4-step02.tar.gz" \
  auto/config kali-config/variant-kacs

mkdir -p /root/kacs/finalize
cd /root/kacs/finalize
rm -rf rootfs filesystem.squashfs
xorriso -indev "$ISO_WSL" -find / -exec lsdl > "$OUT/iso-contents-2026.4-step02.txt" 2>/dev/null || true
xorriso -osirrox on -indev "$ISO_WSL" -extract /live/filesystem.squashfs /root/kacs/finalize/filesystem.squashfs >/dev/null 2>&1
unsquashfs -d rootfs filesystem.squashfs >/dev/null 2>&1
chroot rootfs dpkg-query -W -f='${Package}\t${Version}\t${Section}\t${binary:Summary}\n' \
  | LC_ALL=C sort > "$OUT/package-manifest-2026.4-step02.tsv"

KERNEL_PKG="$(chroot rootfs dpkg-query -W -f='${Package} ${Version}\n' linux-image-amd64 linux-binary-7.2.15+kali-amd64 2>/dev/null | tr '\n' ';' || true)"
KERNEL_FILE="$(chroot rootfs sh -c 'ls -1 /boot/vmlinuz-* 2>/dev/null | head -1' || true)"
LIVE_BUILD_VER="$(dpkg-query -W -f='${Version}' live-build 2>/dev/null || true)"
WSL_DISTRO="$(grep -E '^PRETTY_NAME=' /etc/os-release | cut -d= -f2- | tr -d '\"')"
WSL_OS="$(uname -sr)"
BUILD_DATE_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
ISO_SIZE_BYTES="$(stat -c %s "$ISO")"
ISO_SHA256="$(sha256sum "$ISO" | awk '{print $1}')"
ISO_SHA512="$(sha512sum "$ISO" | awk '{print $1}')"
PACKAGE_COUNT="$(wc -l < "$OUT/package-manifest-2026.4-step02.tsv" | tr -d ' ')"
KERNEL_PACKAGES="$(grep -E '^(linux-image-amd64|linux-binary-7\.2\.15|linux-modules-7\.2\.15|linux-image-7\.2\.15)\b' "$OUT/package-manifest-2026.4-step02.tsv" | awk -F'\t' '{printf "%s=%s; ", $1, $2}')"
LIVE_PACKAGES="$(grep -E '^(live-boot|live-config|live-config-systemd|live-tools)\b' "$OUT/package-manifest-2026.4-step02.tsv" | awk -F'\t' '{printf "%s=%s; ", $1, $2}')"
SYSTEMD="$(grep -E '^systemd\t' "$OUT/package-manifest-2026.4-step02.tsv" | awk -F'\t' '{printf "%s=%s", $1, $2}')"
NM="$(grep -E '^network-manager\t' "$OUT/package-manifest-2026.4-step02.tsv" | awk -F'\t' '{printf "%s=%s", $1, $2}')"
PLY="$(grep -E '^plymouth\t' "$OUT/package-manifest-2026.4-step02.tsv" | awk -F'\t' '{printf "%s=%s", $1, $2}')"
FW="$(grep -E '^kali-linux-firmware\t' "$OUT/package-manifest-2026.4-step02.tsv" | awk -F'\t' '{printf "%s=%s", $1, $2}')"
GRUB="$(grep -E '^(grub-efi-amd64|grub-efi-amd64-bin|grub-pc|grub-common)\t' "$OUT/package-manifest-2026.4-step02.tsv" 2>/dev/null | awk -F'\t' '{printf "%s=%s; ", $1, $2}' || true)"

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
echo "KERNEL_PKG=$KERNEL_PKG"
echo "KERNEL_FILE=$KERNEL_FILE"
echo "PACKAGE_COUNT=$PACKAGE_COUNT"
echo "ISO_SIZE_BYTES=$ISO_SIZE_BYTES"
echo "ISO_SHA256=$ISO_SHA256"
echo "ISO_SHA512=$ISO_SHA512"
echo "KERNEL_PACKAGES=$KERNEL_PACKAGES"
echo "LIVE_PACKAGES=$LIVE_PACKAGES"
echo "SYSTEMD=$SYSTEMD"
echo "NM=$NM"
echo "PLY=$PLY"
echo "FW=$FW"
echo "GRUB=$GRUB"
echo "BUILD_DATE_UTC=$BUILD_DATE_UTC"
