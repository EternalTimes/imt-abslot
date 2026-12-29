#!/usr/bin/env python3
import gzip
import hashlib
import os
import struct
import sys
import tempfile
from pathlib import Path
from validate_shared import check_links, check_data
import x86
from boards import EFI, SYSTEM, FACTORY
from build import BOOTSTRAP, PARTS, SRC, check, digest, extract, run

out, tools, public = (Path(p).resolve() for p in sys.argv[1:])
run(tools/'staging_dir/host/bin/usign','-V','-p',public,'-m',out/'manifest','-x',out/'manifest.sig')
with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
    os.chdir(tmp)
    if not EFI:
        run('python3',SRC/'boot.py')
        run('bash',SRC/'test-boot.sh')
    run('bash',SRC/'test-apps.sh',out,tools,public)
    roots={}
    for line in (out/'manifest').read_text().splitlines()[1:]:
        board,slot,size,packed,raw=line.split()
        path=out/f'root-{slot}.ext4.gz'
        assert board==SYSTEM and int(size)==4294967296 and digest(path)==packed
        with gzip.open(path,'rb') as f:
            assert hashlib.file_digest(f,'sha256').hexdigest()==raw and f.tell()==int(size)
        roots[slot]=raw
    print('Signed update payloads verified',flush=True)
    image=out/FACTORY
    if image.exists():
        with gzip.open(image,'rb') as f:
            prefix=f.read(32*1024*1024)
            if not EFI:
                assert [struct.unpack_from('<II',prefix,454+16*i) for i in range(4)]==PARTS
                assert [prefix[i*512:i*512+4] for i in range(49152,49185,8)]==[b'AAAA',b'AAAA',b'NONE',b'GOOD',b'GOOD']
            for (start,size),name in zip(PARTS,('boot','A','B','data')):
                f.seek(start*512)
                remaining=size*512
                sha=hashlib.sha256()
                with open(name,'wb') as dest:
                    while remaining:
                        block=f.read(min(4*1024*1024,remaining))
                        if not block: raise EOFError(name)
                        if name in roots: sha.update(block)
                        if block.count(0)==len(block): dest.seek(len(block),1)
                        else: dest.write(block)
                        remaining-=len(block)
                    dest.truncate(size*512)
                if not EFI or name!='boot': check(name)
                if name in roots:
                    check_links(name)
                    for source, destpath in {**BOOTSTRAP, 'imt-profile':'/etc/imt-profile'}.items():
                        extract(name,destpath,name+'.'+source)
                        assert digest(name+'.'+source)==digest(SRC/source)
                    assert sha.hexdigest()==roots[name]
                    extract(name,'/etc/imt-ab.pub',name+'.pub')
                    assert digest(name+'.pub')==digest(public)
                    extract(name,'/sbin/appctl',name+'.appctl')
                    assert digest(name+'.appctl')==digest(SRC/'appctl')
                    extract(name,'/sbin/abctl',name+'.ctl')
                    assert digest(name+'.ctl')==digest(SRC/'abctl')
                if name=='data':
                    check_data(name,out)
                if name=='boot' and not EFI:
                    extract(name,'/boot.scr','boot.scr')
                    assert Path('boot.cmd').read_bytes() in Path('boot.scr').read_bytes()
                print(name,'OK',flush=True)
            if EFI: x86.verify(prefix,f.read(x86.TAIL),PARTS)
            assert f.read(1)==b''
if not __debug__: raise RuntimeError('Enable assertions')
