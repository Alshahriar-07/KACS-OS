#!/bin/bash
cd /root/kacs/kali-live || exit 1
for f in \
  kali-config/common/package-lists/standard.list.chroot \
  kali-config/common/package-lists/hardware-support.list.chroot \
  kali-config/common/package-lists/kali.list.binary \
  kali-config/common/package-lists/virtualization.list.chroot \
  kali-config/common/package-lists/linux-headers.list.chroot \
  kali-config/variant-xfce/package-lists/kali.list.chroot \
  kali-config/variant-xfce/hooks/live/remove-bloat-from-recommended-packages.chroot \
  kali-config/common/hooks/live/kali-hacks.chroot \
  kali-config/common/includes.chroot/etc/live/config.conf.d/kali.conf \
  kali-config/common/includes.chroot/usr/lib/live/config/0031-kali-user-setup \
  kali-config/common/includes.binary/isolinux/stdmenu.cfg \
  kali-config/common/bootloaders/grub-pc/config.cfg \
  kali-config/common/bootloaders/grub-pc/grub.cfg \
  kali-config/common/bootloaders/grub-pc/theme.cfg \
  kali-config/common/bootloaders/grub-pc/theme/theme.txt \
  kali-config/common/bootloaders/syslinux_common/menu.cfg \
  kali-config/common/bootloaders/syslinux_common/live.cfg.in; do
  echo "===== $f ====="
  if [ -f "$f" ]; then cat "$f"; else echo "(MISSING)"; fi
done
echo "===== ALL VARIANT FILES ====="
find kali-config -type f | sort
echo "===== build.sh create_image ====="
grep -n "create_image" build.sh
sed -n '/^create_image()/,/^}/p' build.sh
