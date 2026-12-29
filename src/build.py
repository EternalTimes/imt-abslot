#!/usr/bin/env python3
"""Pack a trusted, customized Rockchip ext4 sysupgrade into IMT Shared v2."""
import argparse
import concurrent.futures
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import shared
import x86
from boards import EFI, BOARD, SYSTEM, FACTORY

SRC = Path(__file__).resolve().parent
MIB = 1024**2
PARTS = [(65536,32768), (131072,8388608), (8519680,8388608), (16908288,43909120)]
BOOTSTRAP = {
    'abslot-bootstrap':'/etc/uci-defaults/99-zz-abslot',
    'install.apk':'/usr/share/abslot-bootstrap/install.apk',
    'abslot.pem':'/usr/share/abslot-bootstrap/keys/abslot.pem',
}
FILES = {
    **BOOTSTRAP,
    'imt-profile':'/etc/imt-profile',
    'appctl':'/sbin/appctl', 'data-init':'/etc/init.d/imt-data',
    'zt-defaults':'/etc/uci-defaults/99-imt-zerotier',
    'abctl':'/sbin/abctl', 'init':'/etc/init.d/imt-ab', 'guard':'/usr/libexec/imt-guard',
    'rpc':'/usr/libexec/rpcd/imt.ab', 'menu.json':'/usr/share/luci/menu.d/imt-ab.json',
    'acl.json':'/usr/share/rpcd/acl.d/imt-ab.json', 'view.js':'/www/luci-static/resources/view/imt-ab.js',
    'fstab':'/etc/config/fstab', 'sysupgrade':'/sbin/sysupgrade', 'reset':'/etc/rc.button/reset'
}

if not BOARD.reset:
    del FILES['reset']
if not BOARD.full:
    del FILES['zt-defaults']

def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)

def digest(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def edit(image, commands):
    p = subprocess.run(['debugfs','-w','-f','-',image], input='\n'.join(commands)+'\n',
                       text=True, capture_output=True, check=True)
    errors = [line for line in p.stderr.splitlines() if not line.startswith('debugfs ')]
    if errors:
        raise RuntimeError(errors)

def extract(image, path, output):
    run('debugfs','-R',f'dump {path} {output}',image)
    if not Path(output).stat().st_size:
        raise ValueError(path)

def check(image):
    run('e2fsck','-fn',image,stdout=subprocess.DEVNULL)

def compress(src, dst):
    with open(src,'rb') as f, gzip.open(dst,'wb',compresslevel=1) as g:
        shutil.copyfileobj(f,g,MIB)

def prepare_root(public):
    extract('root','/sbin/sysupgrade','stock')
    if not EFI:
        extract('boot','/kernel.img','kernel')
    if not EFI and Path('kernel').read_bytes()[:4] != bytes.fromhex('d00dfeed'):
        raise ValueError('FIT kernel required')
    listing = subprocess.check_output(['debugfs','-R','ls -p /etc/uci-defaults','root'],text=True)
    config_listing = subprocess.check_output(['debugfs','-R','ls -p /etc/config','root'],text=True)
    cmds = ['mkdir /usr/share/abslot-bootstrap','mkdir /usr/share/abslot-bootstrap/keys',
            'mkdir /boot','mkdir /data','write kernel /boot/kernel.img',
            'write stock /usr/libexec/imt-stock-sysupgrade',
            'sif /usr/libexec/imt-stock-sysupgrade mode 0100755',
            'write public /etc/imt-ab.pub']
    if EFI:
        cmds.append('rm /lib/preinit/79_move_config')
    libexec = subprocess.check_output(['debugfs','-R','ls -p /usr/libexec','root'],text=True)
    if '/rpcd/' not in libexec:
        cmds.append('mkdir /usr/libexec/rpcd')
    if '/package-manager-call/' not in libexec:
        raise ValueError('install luci-app-package-manager in base image first')
    for name in ('98-imt-resize','11-anonmount'):
        if '/'+name+'/' in listing:
            cmds.append('rm /etc/uci-defaults/'+name)
    shutil.copy(public,'public')
    for source,dest in FILES.items():
        shutil.copy(SRC/source,source)
        if source in ('sysupgrade','reset') or (source=='fstab' and '/fstab/' in config_listing):
            cmds.append('rm '+dest)
        mode = '0100644' if source.endswith(('.js','.json','.apk','.pem')) or source in ('fstab','imt-profile') else '0100755'
        cmds.extend([f'write {source} {dest}',f'sif {dest} mode {mode}'])
    cmds.append('symlink /etc/rc.d/S96imt-ab ../init.d/imt-ab')
    edit('root',cmds)
    for name,dest in FILES.items():
        extract('root',dest,'verify')
        if digest('verify') != digest(name):
            raise ValueError(dest)
        Path('verify').unlink()
    check('root')

def slot(letter, out):
    raw = f'root-{letter}'
    run('cp','--sparse=always','root',raw)
    run('tune2fs','-U','random','-L','IMT_'+letter,raw,stdout=subprocess.DEVNULL)
    repair = subprocess.run(['e2fsck','-fy',raw],stdout=subprocess.DEVNULL)
    if repair.returncode not in (0,1):
        repair.check_returncode()
    run('resize2fs',raw,'4G',stdout=subprocess.DEVNULL)
    repair = subprocess.run(['e2fsck','-fy',raw],stdout=subprocess.DEVNULL)
    if repair.returncode not in (0,1):
        repair.check_returncode()
    check(raw)
    assert Path(raw).stat().st_size == 4096*MIB
    gz = out/(raw+'.ext4.gz')
    compress(raw,gz)
    return f'{SYSTEM} {letter} {4096*MIB} {digest(gz)} {digest(raw)}'

def factory(tools, out):
    if EFI:
        prefix,tail = x86.prepare(PARTS)
    else:
        run('python3',SRC/'boot.py')
        run(tools/'mkimage','-A','arm','-O','linux','-T','script','-C','none','-d','boot.cmd','boot.scr')
        edit('boot',['rm /boot.scr','rm /kernel.img','write boot.scr /boot.scr'])
        check('boot')
    run('truncate','-s',str(PARTS[3][1]*512),'data')
    shared.populate()
    check('data')
    if EFI:
        assert len(prefix)==32*MIB
    else:
        with open('base','rb') as f:
            prefix = bytearray(f.read(32*MIB))
        if prefix[510:512] != b'\x55\xaa':
            raise ValueError('bad MBR')
        prefix[440:444] = os.urandom(4)
        for index,(start,size) in enumerate(PARTS):
            struct.pack_into('<B3sB3sII',prefix,446+index*16,128 if index==0 else 0,
                             b'\xfe\xff\xff',0x83,b'\xfe\xff\xff',start,size)
        for sector,tag in zip(range(49152,49185,8),[b'AAAA',b'AAAA',b'NONE',b'GOOD',b'GOOD']):
            offset=sector*512
            if any(prefix[offset:offset+512]):
                raise ValueError('reserved sector occupied')
            prefix[offset:offset+512] = tag*128
    with gzip.open(out/FACTORY,'wb',compresslevel=1) as g:
        g.write(prefix)
        for (start,size),name in zip(PARTS,('boot','root-A','root-B','data')):
            assert g.tell()<=start*512 and Path(name).stat().st_size==size*512
            g.write(bytes(start*512-g.tell()))
            with open(name,'rb') as f:
                shutil.copyfileobj(f,g,4*MIB)
        assert g.tell()==29*1024*MIB
        if EFI: g.write(tail)

def build(args):
    tools=args.ib/'staging_dir/host/bin'
    if EFI:
        meta={'version':{}}
    else:
        run(tools/'fwtool','-i','meta',args.image)
        meta=json.loads(Path('meta').read_text())
        BOARD.validate(meta)
    with gzip.open(args.image,'rb') as src, open('base','wb') as prefix:
        if EFI:
            x86.unpack(src)
        else:
            mbr=src.read(512)
            assert [struct.unpack_from('<II',mbr,i)[0] for i in (454,470)]==[65536,131072]
            prefix.write(mbr)
            prefix.write(src.read(32*MIB-512))
            Path('boot').write_bytes(src.read(16*MIB))
            src.seek(64*MIB)
        # fwtool appends metadata after the gzip stream.
        header=src.read(4096)
        assert header[1080:1082]==b'\x53\xef'
        length=struct.unpack_from('<I',header,1028)[0]*(1024<<struct.unpack_from('<I',header,1048)[0])
        assert 0<length<=4096*MIB
        with open('root','wb') as root:
            root.write(header)
            while root.tell()<length:
                chunk=src.read(min(MIB,length-root.tell()))
                if not chunk: raise EOFError()
                root.write(chunk)
    if EFI:
        meta['version']['revision'] = x86.revision()
    prepare_root(args.keys/'public')
    out=args.out
    out.mkdir(mode=0o700)
    shared.split(tools,out,args.keys,meta['version']['revision'],edit)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        slots=[pool.submit(slot,x,out) for x in 'AB']
        rows=[f"revision {meta['version']['revision']}"]+[s.result() for s in slots]
    manifest=out/'manifest'
    manifest.write_text('\n'.join(rows)+'\n')
    run(tools/'usign','-S','-s',args.keys/'secret','-m',manifest,'-x',out/'manifest.sig')
    run(tools/'usign','-V','-p',args.keys/'public','-m',manifest,'-x',out/'manifest.sig')
    if args.factory: factory(tools,out)
    checksums=''.join(f'{digest(p)}  {p.relative_to(out)}\n' for p in sorted(out.rglob('*')) if p.is_file())
    (out/'SHA256SUMS').write_text(checksums)

if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    for arg in ('image','ib','keys','out'):
        parser.add_argument(arg,type=lambda s:Path(s).resolve())
    parser.add_argument('--factory',action='store_true')
    args=parser.parse_args()
    if not __debug__: parser.error("do not use optimized Python")
    if args.out.exists(): parser.error('choose a fresh output directory')
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        os.chdir(tmp)
        build(args)
