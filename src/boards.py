"""Explicit profiles for the shared-v2 Rockchip MMC layout."""
from dataclasses import dataclass
from pathlib import Path
import os
import sys

@dataclass(frozen=True)
class Board:
    model: str
    disk: str
    uart: str
    reset: bool
    full: bool = False

    @property
    def compatible(self):
        return 'friendlyarm,nanopi-' + self.model

    def validate(self, meta):
        if (self.compatible not in meta['supported_devices']
                or meta['version']['target'] != 'rockchip/armv8'
                or meta['version'].get('board', self.compatible.replace(',', '_')) != self.compatible.replace(',', '_')):
            raise ValueError('image does not match ' + self.compatible)

BOARDS = {
    'r2s': Board('r2s','mmcblk0','0xff130000',True,True),
    'r2s-lite': Board('r2s','mmcblk0','0xff130000',True),
    'r4s': Board('r4s','mmcblk1','0xff1a0000',False),
}
NAME = os.environ.get('IMT_PROFILE','r2s')
if NAME not in BOARDS:
    raise SystemExit('Unsupported IMT_PROFILE: ' + NAME)
BOARD = BOARDS[NAME]
SYSTEM = f'imt-{NAME}-shared-v2'
APP = 'imt-app-v2' if BOARD.full else f'imt-app-{NAME}-v2'
FACTORY = f'imt-{NAME}-factory.img.gz'

def render(folder):
    import shared
    apps = ' '.join(shared.APPS)
    required = ' '.join(x for x in shared.APPS if x not in ('7z','htop','btop'))
    (folder/'imt-profile').write_text(
        f"IMT_BOARD={BOARD.compatible}\nIMT_DISK={BOARD.disk}\nIMT_SYSTEM={SYSTEM}\n"
        f"IMT_FULL={int(BOARD.full)}\nIMT_APP={APP}\nIMT_APPS='{apps}'\nIMT_REQUIRED='{required}'\n")
    fstab = folder/'fstab'
    fstab.write_text(fstab.read_text().replace('@DISK@',BOARD.disk))

if __name__ == '__main__':
    if sys.argv[1:] == ['render']:
        render(Path(__file__).resolve().parent)
    elif sys.argv[1:] == ['profile']:
        print(BOARD.compatible.replace(',','_'))
    else:
        raise SystemExit('expected render or profile')
