#!/bin/sh
[ -n "$IPKG_INSTROOT" ] && exit 0
/usr/libexec/abslot-hooks install
