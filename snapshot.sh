#!/bin/bash
# Build an update from the live ImmortalWrt and Nikki feeds in a disposable WSL tree.
set -euo pipefail
umask 077
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
project=$(cd "$(dirname "$0")" && pwd)
export IMT_PROFILE=${2:-r2s}
factory=()
case "${3:-}" in --factory) factory=(--factory) ;; "") ;; *) exit 2 ;; esac
profile=$(python3 "$project/src/boards.py" profile)
out=$(realpath -m "${1:?usage: bash snapshot.sh NEW_OUTPUT [r2s|r2s-lite|r4s|x86-64] [--factory]}")
[ ! -e "$out" ] || exit 1
scratch=$(mktemp -d "$HOME/imt-snapshot.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
mkdir builder files
if [ "$IMT_PROFILE" = r2s ]; then
    (cd "$project/input" && sha256sum -c online-inputs.sha256)
    tar xzf "$project/input/settings.tar.gz" -C files
fi
target=rockchip/armv8
suffix=ext4-sysupgrade
if [ "$IMT_PROFILE" = x86-64 ]; then
    target=x86/64
    suffix=ext4-combined-efi
fi
url=https://downloads.immortalwrt.org/snapshots/targets/$target
ib=immortalwrt-imagebuilder-${target/\//-}.Linux-x86_64.tar.zst
curl -fsSL --retry 3 "$url/sha256sums" -o sums
curl -fsSL --retry 3 "$url/$ib" -o "$ib"
awk -v name="*$ib" '$2==name' sums | sha256sum -c -
tar --zstd -xf "$ib" -C builder --strip-components=1
cd builder
if [ "$IMT_PROFILE" = r2s ]; then
    packages=$(xargs < "$project/src/packages.txt")
    cp ../files/etc/apk/keys/nikki.pem keys/
    echo 'https://nikkinikki.pages.dev/SNAPSHOT/aarch64_generic/nikki/packages.adb' >> repositories
else
    packages="luci luci-app-package-manager curl flock block-mount jq htop usign"
fi
# Only use the exact ABI compatibility packages alongside the matching pinned builder.
if [ "$IMT_PROFILE" = x86-64 ] && [ -d "$project/input/compat-x86_64" ] && [ "$(sha256sum "../$ib" | cut -d" " -f1)" = d28499b32298dea8a829f8c656cd219ade6156a48c7d897a83355b8789b706ef ]; then
    (cd "$project/input" && sha256sum -c compat-x86_64/SHA256SUMS)
    cp "$project/input/compat-x86_64/"*.apk packages/
    cp "$project/input/compat-x86_64/compat.pem" keys/
elif [ -d "$project/input/compat" ] && [ "$(sha256sum "../$ib" | cut -d' ' -f1)" = db6fcad7f61d0ce0f21fae09a679a423719af46e3c4386f052b7ca71f439dbf3 ]; then
    (cd "$project/input" && grep '  compat/' online-inputs.sha256 | sha256sum -c -)
    cp "$project/input/compat/"*.apk packages/
    cp "$project/input/compat/compat.pem" keys/
fi
make image PROFILE="$profile" PACKAGES="$packages" \
    ROOTFS_PARTSIZE=1024 FILES="$scratch/files" DISABLED_SERVICES="openclash"
image=bin/targets/$target/immortalwrt-${target/\//-}-"$profile"-$suffix.img.gz
test -s "$image"
bash "$project/rebuild.sh" "$out" --image "$image" "${factory[@]}"
cp bin/targets/$target/*"$profile".manifest "$out/packages.manifest"
