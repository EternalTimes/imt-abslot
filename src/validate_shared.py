from pathlib import Path
import subprocess
from shared import APPS, CONFIG, digest

def inode(image, path):
    return subprocess.check_output(['debugfs','-R','stat '+path,image],
                                   text=True,stderr=subprocess.DEVNULL)

def check_links(slot):
    for source, dest in CONFIG.items():
        assert '"/data/'+dest+'"' in inode(slot,source),source
    for name,paths in APPS.items():
        for path in paths:
            if not path.startswith('/etc/'):
                expected = '/data/apps/'+name+'/current/'+Path(path).name
                assert '"'+expected+'"' in inode(slot,path),path
    assert '../init.d/imt-data' in inode(slot,'/etc/rc.d/S09imt-data')

def check_data(image,out):
    folder=Path('check-data')
    folder.mkdir()
    with open('readback.log','w') as log:
        subprocess.run(['debugfs','-R','rdump /apps check-data',image],check=True,stderr=log)
    for name in APPS:
        current=folder/'apps'/name/'current'
        tag=(out/'apps'/name/'manifest').read_text().split()[2]
        assert current.readlink()==Path('versions')/tag,name
        for line in (current/'SHA256SUMS').read_text().splitlines():
            expected,relative=line.split()
            assert digest(current/relative)==expected,relative
    for path in CONFIG.values():
        assert 'Type: directory' in inode(image,'/'+path),path
    assert 'Type: regular' in inode(image,'/.imt-layout')
    print('Shared partition: all configured application versions and private libraries verified',flush=True)
