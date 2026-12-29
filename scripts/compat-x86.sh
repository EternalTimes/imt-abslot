#!/bin/bash
# Only the verified r43295 EFI image and matching builder are supported here.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../input"
[ ! -e compat-x86_64 ] || { echo 'compat-x86_64 already exists' >&2; exit 1; }
sha256sum -c <<'SUMS'
d28499b32298dea8a829f8c656cd219ade6156a48c7d897a83355b8789b706ef  imagebuilder.tar.zst
6128df4df2a23bf40902fc0ee2d1d2acc663b2b806217a351cd9f8d9ce09449f  stock-efi.img.gz
SUMS
tmp=$(mktemp -d "$HOME/imt-compat.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
tar --zstd -xf imagebuilder.tar.zst -C "$tmp" --strip-components=1
gzip -dc stock-efi.img.gz | dd of="$tmp/root" bs=1M iflag=skip_bytes,fullblock skip=33816576 status=none
(
    cd "$tmp"
    export STAGING_DIR_HOST="$PWD/staging_dir/host"
    export PATH="$STAGING_DIR_HOST/bin:$PATH"
    mkdir -m 755 output
    openssl ecparam -name prime256v1 -genkey -noout -out secret.pem
    openssl ec -in secret.pem -pubout -out output/compat.pem
    debugfs -R 'dump /lib/apk/db/installed installed' root
    for pair in 'libubox20261103 libubox.so.20261103' 'libubus20261028 libubus.so.20261028' 'libblobmsg-json20261103 libblobmsg_json.so.20261103'; do
        set -- $pair
        version=$(grep -A1 "^P:$1$" installed | tail -1 | cut -d: -f2)
        mkdir -p "$1/lib"
        chmod 755 "$1" "$1/lib"
        debugfs -R "dump /lib/$2 $1/lib/$2" root
        test -s "$1/lib/$2"
        chmod 755 "$1/lib/$2"
        fakeroot -- bash -ec '
            chown -R 0:0 "$1"
            apk mkpkg --files "$1" --info name:"$1" --info version:"$2" --info arch:x86_64 \
                --info description:"Stock ABI from verified ext4 image" --sign-key secret.pem --output "output/$1-$2.apk"
        ' _ "$1" "$version"
    done
    apk --keys-dir "$PWD/output" verify output/*.apk
)
cp -r "$tmp/output" compat-x86_64
sha256sum compat-x86_64/*.apk compat-x86_64/compat.pem > compat-x86_64/SHA256SUMS
