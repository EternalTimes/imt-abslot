#!/bin/bash
# Run in Ubuntu/WSL, with build intermediates on the Linux filesystem.
set -euo pipefail
umask 077
project=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "${1:?usage: bash rebuild.sh OUTPUT [--profile r2s|r2s-lite|r4s|x86-64] [--factory] [--image PATH]}")
shift
export IMT_PROFILE=${IMT_PROFILE:-r2s}
factory=()
image="$project/input/base.img.gz"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --profile) IMT_PROFILE="$2"; shift 2 ;;
        --factory) factory=(--factory); shift ;;
        --image) image=$(realpath "$2"); shift 2 ;;
        *) echo "Unknown option $1" >&2; exit 2 ;;
    esac
done
[ ! -e "$out" ] || { echo "Choose a fresh output path"; exit 1; }
(cd "$project/input" && grep 'imagebuilder.tar.zst$' SHA256SUMS | sha256sum -c -)
if [ "$image" = "$project/input/base.img.gz" ]; then
    (cd "$project/input" && grep 'base.img.gz$' SHA256SUMS | sha256sum -c -)
fi
scratch=$(mktemp -d "$HOME/imt-build.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
cd "$scratch"
mkdir tools
tar --zstd -xf "$project/input/imagebuilder.tar.zst" -C tools --strip-components=1
cp -r "$project/src" .
python3 src/boards.py render
dist="$project/luci-app-abslot/dist"
if [ "$IMT_PROFILE" = x86-64 ]; then dist="$dist/x86_64"; fi
(cd "$dist" && sha256sum -c SHA256SUMS)
mkdir signing
cp "$dist/abslot.pem" signing/
cp "$dist"/luci-app-abslot-*.apk src/install.apk
tools/staging_dir/host/bin/apk --keys-dir "$scratch/signing" verify src/install.apk
cp signing/abslot.pem src/
python3 src/build.py "$image" tools "$project/keys" result "${factory[@]}"
python3 src/verify.py result tools "$project/keys/public"
mkdir -p "$(dirname "$out")"
cp -r result "$out"
(cd "$out" && sha256sum -c SHA256SUMS)
