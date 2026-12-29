"""Move user-space payloads out of both system slots before signing them."""
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
from boards import BOARD, APP

APPS = {
    'mihomo': ['/usr/libexec/mihomo'],
    'cloudflared': ['/usr/bin/cloudflared'],
    'yq': ['/usr/bin/yq', '/usr/bin/library'],
    'nexusd': ['/usr/bin/nexusd'],
    'mantle': ['/etc/g94nexus/core/mantle-core'],
    'openclash': ['/etc/openclash/core/clash_meta'],
    '7z': ['/usr/bin/7zz'],
    'btop': ['/usr/bin/btop'],
    'htop': ['/usr/bin/htop'],
    'jq': ['/usr/bin/jq'],
}
CONFIG = {
    '/etc/nikki/profiles':'config/nikki/profiles',
    '/etc/nikki/subscriptions':'config/nikki/subscriptions',
    '/etc/nikki/run':'cache/nikki',
    '/etc/g94nexus':'config/g94nexus',
    '/etc/openclash':'config/openclash',
    '/etc/cloudflared':'config/cloudflared',
}
if not BOARD.full:
    APPS = {k:APPS[k] for k in ('htop','jq')}
    CONFIG = {}
DATA = Path('shared')
TREE = Path('unpacked')

def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)

def digest(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def needed(path):
    dynamic = subprocess.check_output(['readelf','-d',path],text=True)
    return re.findall(r'NEEDED.*\[(.*?)\]',dynamic)

def libraries(binaries):
    result = {}
    queue = list(binaries)
    while queue:
        for soname in needed(queue.pop()):
            if soname in result:
                continue
            if not re.fullmatch(r'[a-zA-Z0-9.+_-]+',soname):
                raise ValueError(soname)
            library = next((d/soname for d in (TREE/'lib',TREE/'usr/lib') if (d/soname).exists()),None)
            if not library or not library.resolve().is_relative_to(TREE.resolve()):
                raise ValueError('Missing library '+soname)
            result[soname] = library.resolve()
            queue.append(library)
    return result

def make_app(name, paths, tools, out, keys, rev):
    binaries = [TREE/p[1:] for p in paths]
    libs = libraries(binaries)
    files = {p.name:p for p in binaries}
    files.update({'lib/'+n:p for n,p in libs.items()})
    identity = hashlib.sha256()
    for dest,src in sorted(files.items()):
        identity.update((dest+digest(src)).encode())
    tag = rev+'-'+identity.hexdigest()[:12]
    if not re.fullmatch('[A-Za-z0-9_-]+',tag):
        raise ValueError('invalid revision')
    base = DATA/'apps'/name
    version = base/'versions'/tag
    version.mkdir(parents=True)
    for dest,src in files.items():
        target = version/dest
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(src,target)
        target.chmod(0o755)
    private = '/data/apps/'+name+'/versions/'+tag+'/lib'
    for binary in binaries:
        if needed(binary):
            if 'libc.so' not in libs:
                raise ValueError('musl required')
            program = version/binary.name
            if name in ('7z','btop','htop','jq'):
                # OpenWrt strips section headers on these utilities. Use the private musl loader.
                actual = 'lib/'+binary.name
                program.rename(version/actual)
                files[actual] = binary
                program.write_text(f'#!/bin/sh\nexec {private}/libc.so --library-path {private} {private}/{binary.name} "$@"\n')
                program.chmod(0o755)
            else:
                run(tools/'patchelf','--set-interpreter',private+'/libc.so',
                    '--set-rpath',private,program)
    for directory in (base,version.parent,version,version/'lib'):
        if directory.is_dir():
            directory.chmod(0o755)
    sums = ''.join(f'{digest(version/p)}  {p}\n' for p in sorted(files))
    (version/'SHA256SUMS').write_text(sums)
    (base/'current').symlink_to('versions/'+tag)
    package = out/'apps'/name
    package.mkdir(parents=True)
    payload = package/'payload.tgz'
    with tarfile.open(payload,'w:gz',compresslevel=3) as archive:
        for path in sorted(version.rglob('*')):
            if not path.is_file():
                continue
            info = archive.gettarinfo(str(path),arcname=str(path.relative_to(version)))
            info.uid = info.gid = 0
            info.uname = info.gname = 'root'
            with path.open('rb') as f:
                archive.addfile(info,f)
    manifest=package/'manifest'
    manifest.write_text(f'{APP} {name} {tag} {digest(payload)}\n')
    run(tools/'usign','-S','-s',keys/'secret','-m',manifest,'-x',package/'manifest.sig')
    return tag

def remove_tree(path,commands):
    local=TREE/path[1:]
    if any(c in path for c in '"\\\n\r'):
        raise ValueError('unsupported entry name')
    if local.is_symlink() or local.is_file():
        commands.append('rm "'+path+'"')
    elif local.is_dir():
        for child in sorted(local.iterdir()):
            remove_tree(path+'/'+child.name,commands)
        commands.append('rmdir "'+path+'"')
    else:
        raise ValueError(path)

def split(tools,out,keys,revision,edit):
    TREE.mkdir()
    with open('extract.log','w') as log:
        run('debugfs','-R','rdump / unpacked','root',stderr=log)
    DATA.mkdir(mode=0o755)
    DATA.chmod(0o755)
    (DATA/'.imt-layout').write_text('shared-v2\n')
    for d in ('apps','bin','config','cache','config/zerotier','backup','update'):
        (DATA/d).mkdir()
    for d in ('apps','bin'):
        (DATA/d).chmod(0o755)
    commands=[]
    for path,relative in CONFIG.items():
        target=DATA/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(TREE/path[1:],target,symlinks=True)
        remove_tree(path,commands)
        commands.append(f'symlink {path} /data/{relative}')
    for name,paths in APPS.items():
        make_app(name,paths,tools,out,keys,revision)
        for path in paths:
            command=Path(path).name
            link='/data/apps/'+name+'/current/'+command
            (DATA/'bin'/command).symlink_to(link)
            shared=next((p for p in CONFIG if path.startswith(p+'/')),None)
            if shared:
                dest=DATA/CONFIG[shared]/path[len(shared)+1:]
                dest.unlink()
                dest.symlink_to(link)
            else:
                commands += ['rm '+path,'symlink '+path+' '+link]
    commands += ['symlink /etc/rc.d/S09imt-data ../init.d/imt-data']
    edit('root',commands)
    run('zerofree','root')
    run('e2fsck','-fn','root',stdout=subprocess.DEVNULL)

def populate():
    run('fakeroot','--','sh','-ec',
        'chown -hR 0:0 shared && mkfs.ext4 -q -F -L IMT_DATA -O ^orphan_file,^metadata_csum_seed -d shared data')
