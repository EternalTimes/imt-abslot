"""UEFI/GPT backend. Operate on regular files only, never host disks."""
import json
import os
from pathlib import Path
import re
import subprocess
import uuid

MIB = 1024**2
TAIL = MIB
TAGS = dict(zip(range(49152,49185,8), ('AAAA','AAAA','NONE','GOOD','GOOD')))

def run(*args):
    return subprocess.check_output(args, text=True)

def env(tag):
    return f'# GRUB Environment Block\ntag={tag}\n'.encode().ljust(1024,b'#')

def unpack(src):
    # Parse the primary GPT from the combined-efi image, before any trailing metadata.
    header = src.read(MIB//4)
    if header[512:520] != b'EFI PART':
        raise ValueError('expected x86-64 combined-efi GPT')
    def number(pos, length=8):
        return int.from_bytes(header[pos:pos+length],'little')
    offset = number(584)*512
    if offset != 1024 or number(596,4) != 128:
        raise ValueError('unexpected GPT entries')
    start, end = number(offset+32), number(offset+40)
    root = number(offset+160)
    if not (34 <= start <= end < root <= 524288):
        raise ValueError('unexpected ESP or root location')
    src.seek(start*512)
    Path('stock.esp').write_bytes(src.read((end-start+1)*512))
    run('mcopy','-i','stock.esp','::/boot/vmlinuz','kernel')
    kernel = Path('kernel').read_bytes()
    if kernel[514:518] != b'HdrS' or not kernel[566] & 1:
        raise ValueError('64-bit Linux bzImage required')
    src.seek(root*512)

def revision():
    release = run('debugfs','-R','cat /etc/openwrt_release','root')
    if "DISTRIB_TARGET='x86/64'" not in release or "DISTRIB_ARCH='x86_64'" not in release:
        raise ValueError('x86/64 root required')
    return re.search(r"^DISTRIB_REVISION='([a-zA-Z0-9_-]+)'$",release,re.M)[1]

def grub_config(ids):
    lines = [
        'serial --unit=0 --speed=115200', 'terminal_output console serial',
        "if ! regexp --set=1:disk '^(hd[0-9]+),gpt1$' \"$root\"; then halt; fi",
        'set good=A', 'set trial=NONE', 'set readyA=VOID', 'set readyB=VOID',
    ]
    for sector, key in [(49160,'good'),(49152,'good'),(49168,'trial'),(49176,'readyA'),(49184,'readyB')]:
        lines.extend(['set tag=VOID', f'load_env -f "($disk){sector}+2" tag'])
        if key == 'good':
            for slot in 'AB':
                lines.append(f'if [ "$tag" = {slot*4} ]; then set good={slot}; fi')
        else:
            lines.append(f'set {key}=$tag')
    lines += ['set chosen=$good','set mode=normal','set left=0']
    for slot, other in [('A','B'),('B','A')]:
        lines.append(f'if [ "$good" = {other} -a "$ready{slot}" = GOOD ]; then')
        for count in range(1,4):
            nxt = slot + str(count-1)*3 if count > 1 else 'NONE'
            lines += [
                f'if [ "$trial" = {slot}{str(count)*3} ]; then',
                f'set tag={nxt}',
                'if save_env -f "($disk)49168+2" tag; then',
                'set tag=VOID',
                'load_env -f "($disk)49168+2" tag',
                f'if [ "$tag" = {nxt} ]; then set chosen={slot}; set mode=trial; set left={count-1}; fi',
                'fi','fi']
        lines.append('fi')
    for op in ['=', '!=']:
        for slot, part in [('A',2),('B',3)]:
            lines += [
                f'if [ "$chosen" {op} {slot} -a "$ready{slot}" = GOOD ]; then',
                f'echo IMT slot={slot} mode=$mode remaining=$left',
                f'if linux ($disk,gpt{part})/boot/kernel.img root=PARTUUID={ids[part]} rw rootwait=15 panic=5 console=tty1 console=ttyS0,115200n8 noinitrd imt.slot={slot} imt.mode=$mode imt.left=$left; then boot; fi',
                'fi']
        lines.append('set mode=fallback')
    return '\n'.join(lines+['echo No bootable IMT slot','halt',''])

def prepare(parts):
    size = (parts[-1][0]+parts[-1][1])*512
    ids = {i:str(uuid.uuid4()) for i in range(1,5)}
    run('truncate','-s',str(size+TAIL),'table')
    options = []
    for i,(start,length) in enumerate(parts,1):
        options.extend(['-n',f'{i}:{start}:{start+length-1}','-t',f'{i}:'+('ef00' if i==1 else '8300'),'-u',f'{i}:{ids[i]}'])
    run('sgdisk','-o',*options,'table')
    with open('table','rb') as f:
        prefix = bytearray(f.read(parts[0][0]*512))
        f.seek(size)
        tail = f.read()
    for sector, tag in TAGS.items():
        prefix[sector*512:sector*512+1024] = env(tag)
    Path('grub.cfg').write_text(grub_config(ids))
    run('grub-script-check','grub.cfg')
    modules = os.getenv('GRUB_MODULES','/usr/lib/grub/x86_64-efi')
    run('grub-mkimage','-d',modules,'-O','x86_64-efi','-p','/EFI/BOOT','-o','BOOTX64.EFI',
        'part_gpt','fat','ext2','serial','terminal','normal','linux','loadenv','regexp','echo','test','halt','reboot')
    run('mkfs.fat','-C','boot',str(parts[0][1]//2))
    run('mmd','-i','boot','::EFI','::EFI/BOOT')
    run('mcopy','-i','boot','BOOTX64.EFI','grub.cfg','::EFI/BOOT/')
    return prefix,tail

def verify(prefix,tail,parts):
    assert len(tail)==TAIL
    for sector,tag in TAGS.items():
        assert prefix[sector*512:sector*512+1024]==env(tag)
    with open('table','wb') as f:
        f.write(prefix)
        f.seek(sum(parts[-1])*512)
        f.write(tail)
    assert 'No problems found' in run('sgdisk','-v','table')
    entries = json.loads(run('sfdisk','--json','table'))['partitiontable']['partitions']
    assert [(p['start'],p['size']) for p in entries]==parts
    run('fsck.fat','-n','boot')
    assert run('mtype','-i','boot','::EFI/BOOT/grub.cfg') == grub_config({i:p['uuid'].lower() for i,p in enumerate(entries,1)})
    run('mcopy','-i','boot','::EFI/BOOT/BOOTX64.EFI','loader')
    assert Path('loader').read_bytes()[:2] == b'MZ'
