#!/bin/bash
cd /root/kacs/kali-live || exit 1
for f in \
  kali-config/common/bootloaders/grub-pc/config.cfg \
  kali-config/common/bootloaders/grub-pc/grub.cfg \
  kali-config/common/bootloaders/grub-pc/theme.cfg \
  kali-config/common/bootloaders/grub-pc/theme/theme.txt \
  kali-config/common/bootloaders/syslinux_common/menu.cfg \
  kali-config/common/bootloaders/syslinux_common/live.cfg.in \
  kali-config/common/includes.binary/isolinux/stdmenu.cfg \
  kali-config/common/includes.installer/preseed.cfg; do
  echo "===== $f ====="
  if [ -f "$f" ]; then cat "$f"; else echo "(MISSING)"; fi
done
echo "===== live-build data files ====="
find /usr/share/live/build -maxdepth 3 -type f | grep -E "grub|syslinux|bootloaders" | head -60
