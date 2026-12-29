"""Boot an isolated disposable copy under OVMF and test trial exhaustion."""
import gzip
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time

def boot(slot,mode,left,full=False,rollback=False):
    firmware = Path(os.environ.get('OVMF_DIR','/usr/share/OVMF'))
    shutil.copy(firmware/'OVMF_VARS_4M.fd','vars.fd')
    storage = {
        'virtio':['-drive','if=virtio,format=raw,file=test.img'],
        'sata':['-device','ahci,id=sata','-drive','if=none,id=drv,format=raw,file=test.img',
                '-device','ide-hd,drive=drv,bus=sata.0'],
        'nvme':['-drive','if=none,id=drv,format=raw,file=test.img',
                '-device','nvme,drive=drv,serial=IMTTEST'],
    }[os.getenv('IMT_BUS','virtio')]
    cmd = ['qemu-system-x86_64','-accel',os.getenv('QEMU_ACCEL','kvm'),'-m','768',
           '-nodefaults','-display','none','-serial','stdio','-no-reboot',
           '-nic','user,model=e1000,restrict=on',
           '-drive',f'if=pflash,format=raw,readonly=on,file={firmware}/OVMF_CODE_4M.fd',
           '-drive','if=pflash,format=raw,file=vars.fd',
           *storage]
    expect = f'imt.slot={slot} imt.mode={mode} imt.left={left}'.encode()
    p = subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    log = bytearray()
    end = time.monotonic()+100
    sent = False
    try:
        while time.monotonic()<end:
            if not select.select([p.stdout],[],[],1)[0]: continue
            buf = os.read(p.stdout.fileno(),8192)
            if not buf: break
            log.extend(buf)
            if expect not in log: continue
            if not full:
                print(expect.decode(),flush=True)
                return
            if not sent and b'entered forwarding state' in log:
                sent=True
                time.sleep(6)
                p.stdin.write(b'\r')
                p.stdin.flush()
                time.sleep(1)
                p.stdin.write(b'abctl status; mount | grep /data; apk info -e luci-app-abslot; ubus call abslot status; appctl verify jq && abctl health && echo TEST_"OK"\r')
                p.stdin.flush()
            if b'TEST_OK' in log and b'"active":"'+slot.encode()+b'"' in log and b'"shared": true' in log:
                print(expect.decode(), 'health, appctl and LuCI RPC OK',flush=True)
                if rollback:
                    p.stdin.write(b'abctl rollback\r')
                    p.stdin.flush()
                    p.communicate(timeout=35)
                    if p.returncode: raise RuntimeError('manual rollback failed')
                return
        raise RuntimeError(bytes(log[-2800:]).decode(errors='replace'))
    finally:
        p.terminate()
        p.wait(timeout=10)

def test():
    boot('A','normal',0,True)
    with open('test.img','r+b') as disk:
        disk.seek(49168*512)
        block = disk.read(1024)
        if b'tag=NONE' not in block: raise ValueError('unexpected trial record')
        disk.seek(49168*512)
        disk.write(block.replace(b'tag=NONE',b'tag=B333'))
    for n in (2,1,0): boot('B','trial',n,n==2)
    boot('A','normal',0,True,rollback=True)
    boot('B','normal',0,True)

if __name__ == '__main__':
    image = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        with gzip.open(image,'rb') as src, open('test.img','wb') as disk:
            while block:=src.read(4*1024*1024):
                if block.count(0)==len(block): disk.seek(len(block),1)
                else: disk.write(block)
            disk.truncate()
        test()
