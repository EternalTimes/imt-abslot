#!/bin/bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
cp -r "$root/src" .
if IMT_PROFILE=unknown python3 src/boards.py profile 2>/dev/null; then exit 1; fi
for profile in r2s r2s-lite r4s; do
    export IMT_PROFILE=$profile
    cp "$root/src/fstab" src/
    python3 src/boards.py render
    . src/imt-profile
    test "$IMT_SYSTEM" = "imt-$profile-shared-v2"
    grep -F "/dev/${IMT_DISK}p4" src/fstab
    python3 src/boot.py
    bash src/test-boot.sh
    if [ "$profile" = r4s ]; then
        test "$IMT_DISK" = mmcblk1
        grep -q '0xff1a0000' boot.cmd
        if grep -q 'gpio input' boot.cmd; then exit 1; fi
    else
        test "$IMT_DISK" = mmcblk0
        grep -q '0xff130000' boot.cmd
        grep -q 'gpio input' boot.cmd
    fi
    if [ "$profile" = r2s ]; then
        test "$IMT_APP" = imt-app-v2
    else
        test "$IMT_APPS" = 'htop jq'
        test "$IMT_APP" = "imt-app-$profile-v2"
    fi
    PYTHONPATH=src python3 - <<'PY'
from boards import BOARD
for model in ['r2s','r4s','r4se','r4s-enterprise']:
    meta = dict(supported_devices=['friendlyarm,nanopi-'+model], version=dict(target='rockchip/armv8'))
    try:
        BOARD.validate(meta)
    except ValueError:
        assert BOARD.model != model
    else:
        assert BOARD.model == model
PY
    echo "$profile OK"
done
