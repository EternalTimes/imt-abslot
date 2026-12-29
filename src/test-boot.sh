#!/bin/bash
# Exercise the generated U-Boot script, with RAM, eMMC/SD and bootm replaced by mocks.
set -eu
devnum=1
kernel_addr_r=0x02080000
declare -A disk
setenv() { printf -v "$1" '%s' "$2"; }
mmc() {
    case $1 in
        dev) return 0 ;;
        read) ram=${disk[$3]} ;;
        write) [ "$fault" = no ] || return 1; disk[$3]=$ram ;;
        *) exit 1 ;;
    esac
}
itest.l() { [ "$2" = '==' ] && [ "$ram" = "$3" ]; }
mw.l() { ram=$2; }
gpio() { [ "$pressed" = yes ]; }
sleep() { :; }
part() { uuid=$3; }
load() { [ "$2" != "$bad" ]; }
bootm() {
    [[ "$bootargs" == *"imt.slot=$expected imt.mode=$reason "* ]] || { echo "$bootargs"; exit 1; }
    return 0
}
reset() { echo 'unexpected reset'; exit 1; }
# A successful bootm never returns to U-Boot.
sed 's/^bootm .*/&; return 0/' boot.cmd > mocked.cmd
boot() {
    expected=$1
    reason=$2
    . ./mocked.cmd
}
fault=no
pressed=no
bad=none
disk[0xc000]=0x41414141
disk[0xc008]=0x41414141
disk[0xc018]=0x444f4f47
disk[0xc020]=0x444f4f47
disk[0xc010]=0x454e4f4e
boot A normal
disk[0xc010]=0x33333342
fault=yes
boot A normal
fault=no
boot B trial
boot B trial
boot B trial
boot A normal
pressed=yes
if grep -q "gpio input" boot.cmd; then boot B button; else boot A normal; fi
pressed=no
bad=1:2
boot B fallback
bad=none
disk[0xc020]=0x44494f56
disk[0xc010]=0x33333342
boot A normal
disk[0xc020]=0x444f4f47
disk[0xc000]=0x42424242
disk[0xc008]=0x42424242
boot B normal
disk[0xc010]=0x33333341
boot A trial
boot A trial
boot A trial
boot B normal
disk[0xc000]=0
boot B normal
echo 'Boot state tests passed'
