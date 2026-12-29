#!/bin/bash
set -euo pipefail
umask 077
project=$(cd "$(dirname "$0")" && pwd)
base="$(dirname "$project")"
dest="$project/dist"
export ABSLOT_ARCH=${ABSLOT_ARCH:-aarch64_generic}
case "$ABSLOT_ARCH" in
    x86_64) dest="$dest/x86_64" ;;
    aarch64_generic) ;;
    *) exit 2 ;;
esac
temp=$(mktemp -d "$HOME/abslot-package.XXXXXXXX")
trap 'rm -rf -- "$temp"' EXIT
cd "$temp"
mkdir -p "$dest" "$base/keys"
if [ -z "${IB_ROOT:-}" ]; then
    (cd "$base/input"; grep 'imagebuilder.tar.zst$' SHA256SUMS | sha256sum -c -)
    tar --zstd -xf "$base/input/imagebuilder.tar.zst" --strip-components=1
    IB_ROOT=$PWD
fi
apk="$IB_ROOT/staging_dir/host/bin/apk"
key=${ABSLOT_SIGNING_KEY:-"$base/keys/abslot-signing.pem"}
if [ ! -f "$key" ]; then
    openssl ecparam -name prime256v1 -genkey -noout -out "$key"
fi
mkdir signing
openssl ec -in "$key" -pubout -out signing/abslot.pem
cp -R "$project/root" root
find root -type d -exec chmod 755 {} +
find root -type f -exec chmod 644 {} +
chmod 755 root/usr/libexec/abslot-* root/usr/libexec/rpcd/abslot root/lib/apk/commit_hooks.d/90-abslot
package=luci-app-abslot-1.2.0-r1.apk
export STAGING_DIR_HOST="$IB_ROOT/staging_dir/host"
export PATH="$STAGING_DIR_HOST/bin:$PATH"
"$STAGING_DIR_HOST/bin/fakeroot" -- bash -ec '
    chown -R 0:0 root
    "$1" mkpkg --files root --info name:luci-app-abslot --info version:1.2.0-r1 \
        --info arch:"$ABSLOT_ARCH" --info "description:LuCI A/B slots and shared apps for IMT Shared v2" \
        --info "depends:luci-base rpcd jshn" --script post-install:"$2/install.sh" \
        --script post-upgrade:"$2/install.sh" --script pre-deinstall:"$2/remove.sh" \
        --sign-key "$3" --output "$4"
' build "$apk" "$project" "$key" "$package"
"$apk" --keys-dir "$PWD/signing" verify "$package"
cp "$package" signing/abslot.pem "$dest/"
(cd "$dest"; sha256sum "$package" abslot.pem > SHA256SUMS)
