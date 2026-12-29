import os, shutil, socket, subprocess, time
from pathlib import Path

run = Path('/root/kacs/qemu-probe')
if run.exists():
    shutil.rmtree(run)
run.mkdir(parents=True)
vars_copy = run / 'OVMF_VARS_4M.fd'
shutil.copyfile('/usr/share/OVMF/OVMF_VARS_4M.fd', vars_copy)
mon = run / 'mon.sock'
ppm = run / 'screen.ppm'
cmd = [
    'qemu-system-x86_64', '-enable-kvm', '-cpu', 'host', '-m', '1024', '-smp', '1',
    '-display', 'none', '-vga', 'std',
    '-drive', 'if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd',
    '-drive', f'if=pflash,format=raw,unit=1,file={vars_copy}',
    '-monitor', f'unix:{mon},server=on,wait=off',
    '-serial', 'none',
]
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
sock = None
for _ in range(100):
    if mon.exists():
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(str(mon))
            break
        except OSError:
            sock = None
    time.sleep(0.1)
time.sleep(5)
if sock is None:
    print('MONITOR CONNECT FAIL', p.stderr.read().decode(errors='replace'))
else:
    sock.settimeout(1)
    try:
        sock.recv(4096)
    except Exception:
        pass
    sock.sendall(f'screendump {ppm}\n'.encode())
    time.sleep(2)
    if ppm.exists():
        print('SCREENDUMP_OK', ppm.stat().st_size)
    else:
        try:
            print('SCREENDUMP_FAIL', sock.recv(4096))
        except Exception as exc:
            print('SCREENDUMP_FAIL_NO_RESPONSE', exc)
    sock.close()
p.terminate()
try:
    p.wait(timeout=5)
except subprocess.TimeoutExpired:
    p.kill()
print('stderr:', p.stderr.read().decode(errors='replace')[:1000])
