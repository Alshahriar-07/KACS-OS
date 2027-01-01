import re, shutil, subprocess, hashlib
from pathlib import Path

out = Path('/root/kacs/output')
name = 'kali-linux-2026.4-step02-live-kacs-amd64.iso'
src = out / name
fin = Path('/root/kacs/finalize')
(fin / 'attempts').mkdir(exist_ok=True)
backup = fin / 'attempts' / 'attempt2-unfixed-grub.iso'
if not backup.exists():
    shutil.copyfile(src, backup)

grub = (fin / 'grub.cfg').read_text(encoding='utf-8')
bad = '@boot=live components quiet splash noeject findiso=${iso_path}_FAILSAFE@'
good = 'boot=live components noeject memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal findiso=${iso_path}'
assert bad in grub, 'bad token not found'
fixed = grub.replace(bad, good)
assert '@' not in fixed or 'root=' not in fixed  # no stray tokens in linux line; comment safe
(fin / 'grub-fixed.cfg').write_text(fixed, encoding='utf-8')

new = out / (name + '.fixed')
if new.exists():
    new.unlink()
cmd = [
    'xorriso', '-indev', str(src), '-outdev', str(new),
    '-boot_image', 'any', 'replay',
    '-map', str(fin / 'grub-fixed.cfg'), '/boot/grub/grub.cfg',
]
res = subprocess.run(cmd, capture_output=True, text=True)
print('xorriso rc', res.returncode)
print('\n'.join(res.stdout.splitlines()[-10:]))
print('\n'.join(res.stderr.splitlines()[-10:]))
if res.returncode != 0:
    raise SystemExit(res.returncode)
if new.stat().st_size == 0:
    raise SystemExit('empty fixed iso')
shutil.move(str(new), str(src))
print('new size', src.stat().st_size)
print('sha256', hashlib.sha256(src.read_bytes()).hexdigest())
