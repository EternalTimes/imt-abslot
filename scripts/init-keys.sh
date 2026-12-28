#!/bin/bash
# Initialize a new deployment only. Do not replace existing signing keys.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p keys
if [[ -e keys/secret || -e keys/public ]]; then
    echo 'Existing key material found. Use the original pair for updates.' >&2
    exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
(cd input && grep 'imagebuilder.tar.zst$' SHA256SUMS | sha256sum -c -)
tar --zstd -xf input/imagebuilder.tar.zst -C "$tmp" --strip-components=1
"$tmp/staging_dir/host/bin/usign" -G -s keys/secret -p keys/public -c 'IMT Shared v2'
echo 'Back up keys securely before deploying.'
