#!/bin/bash
export DEBIAN_FRONTEND=noninteractive
echo "=== INSTALL TOOLS ==="
apt-get install -y --no-install-recommends imagemagick ovmf python3 2>&1 | tail -5
echo "=== VERSIONS ==="
dpkg-query -W -f='${Package}\t${Version}\n' live-build git qemu-system-x86 qemu-utils xorriso isolinux syslinux-common dosfstools mtools imagemagick ovmf python3 2>&1
echo "=== LIVE BUILD VERSION ==="
dpkg-query -W -f='${Package}\t${Version}\n' live-build
echo "=== KEYRING ==="
gpg --show-keys --with-fingerprint /usr/share/keyrings/kali-archive-keyring.pgp 2>&1 | head -30
echo "=== KEYRING FILE HASH ==="
sha256sum /usr/share/keyrings/kali-archive-keyring.pgp
echo "=== OS RELEASE ==="
cat /etc/os-release
echo "=== KALI-LAST-SNAPSHOT RELEASE ==="
curl -fsSL http://http.kali.org/kali/dists/kali-last-snapshot/Release | grep -E '^(Suite|Codename|Date|Origin|Label|Version):'
echo "=== CANDIDATE PACKAGES ==="
for p in network-manager plymouth kali-linux-firmware kali-linux-core nmap sudo curl wget ca-certificates pciutils usbutils lshw htop nano vim-tiny tmux parted gdisk dosfstools e2fsprogs exfatprogs ntfs-3g iproute2 iputils-ping dnsutils net-tools iw wireless-tools rfkill ethtool wpasupplicant firmware-linux-free qemu-guest-agent spice-vdagent; do
  apt-cache show "$p" 2>/dev/null | awk -v p="$p" 'BEGIN{FS=": "} /^Version:/{v=$2} /^Installed-Size:/{s=$2} /^Package:/{n=$2} END{if(n!=""){printf "%s\t%s\t%s KB\n", n, v, s} else {printf "%s\tNOT FOUND\n", p}}'
done
echo "=== KALI-LINUX-CORE DEPENDS ==="
apt-cache depends kali-linux-core 2>&1 | head -60
