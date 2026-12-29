"""Generate a U-Boot script for Rockchip MMC. State is outside SPL and partitions."""
from pathlib import Path
from boards import BOARD

lines = []
emit = lines.append
addr = '${kernel_addr_r}'

def word(tag):
    return hex(int.from_bytes(tag.encode('ascii'), 'little'))

def read(sector):
    return f'mmc read {addr} {sector:#x} 1'

def match(tag):
    return f'itest.l *{addr} == {word(tag)}'

def write(sector, tag):
    return f'mw.l {addr} {word(tag)} 80 && mmc write {addr} {sector:#x} 1'

emit('if mmc dev ${devnum}; then')
# Primary and mirror contain the last confirmed system.
emit('setenv good unknown')
for sector in [0xc008, 0xc000]:
    emit(f'if {read(sector)}; then')
    for slot in 'AB':
        emit(f'if {match(slot*4)}; then setenv good {slot}; fi')
    emit('fi')
emit('if test "${good}" = unknown; then setenv good A; fi')
emit('setenv chosen ${good}')
emit('setenv mode normal')
emit('setenv remaining 0')
for slot, sector in [('A',0xc018),('B',0xc020)]:
    emit(f'setenv ready{slot} no')
    emit(f'if {read(sector)} && {match("GOOD")}; then setenv ready{slot} yes; fi')
# Reset key is GPIO0_A0, active low. A failed GPIO read must not select a slot.
emit('setenv button no')
if BOARD.reset:
    emit('if gpio input 0; then sleep 1; if gpio input 0; then setenv button yes; fi; fi')
for good, other in [('A','B'),('B','A')]:
    emit(f'if test "${{good}}" = {good} && test "${{ready{other}}}" = yes; then')
    emit('if test "${button}" = yes; then')
    emit(f'setenv chosen {other}; setenv mode button')
    emit(f'elif {read(0xc010)}; then')
    for n in [1,2,3]:
        tag = other + str(n)*3
        next_tag = other + str(n-1)*3 if n>1 else 'NONE'
        emit(f'if {match(tag)}; then')
        emit(f'if {write(0xc010,next_tag)} && {read(0xc010)} && {match(next_tag)}; then')
        emit(f'setenv chosen {other}; setenv mode trial; setenv remaining {n-1}')
        emit('fi; fi')
    emit('fi; fi')
# Never try a slot whose update was interrupted.
for phase in ['selected','fallback']:
    for slot, part in [('A',2),('B',3)]:
        op = '=' if phase=='selected' else '!='
        emit(f'if test "${{chosen}}" {op} {slot} && test "${{ready{slot}}}" = yes; then')
        emit(f'if part uuid mmc ${{devnum}}:{part} uuid && load mmc ${{devnum}}:{part} {addr} /boot/kernel.img; then')
        emit('setenv bootargs "coherent_pool=2M console=tty1 console=ttyS2,1500000 earlycon=uart8250,mmio32,'+BOARD.uart+' root=PARTUUID=${uuid} rw rootwait=15 panic=5 imt.slot='+slot+' imt.mode=${mode} imt.left=${remaining}"')
        emit('bootm '+addr)
        emit('fi; fi')
    emit('setenv mode fallback')
emit('fi')
emit('reset')
Path('boot.cmd').write_text('\n'.join(lines)+'\n')
