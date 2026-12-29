#!/bin/bash
# Offline checks without a router, firmware or private keys.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
(cd luci-app-abslot/dist && sha256sum -c SHA256SUMS)
(cd luci-app-abslot/dist/x86_64 && sha256sum -c SHA256SUMS)
for file in *.sh scripts/*.sh src/*.sh luci-app-abslot/*.sh; do bash -n "$file"; done
for file in src/* luci-app-abslot/root/usr/libexec/* luci-app-abslot/root/usr/libexec/rpcd/abslot luci-app-abslot/root/lib/apk/commit_hooks.d/*; do
    if [[ -f $file ]] && head -1 "$file" | grep -q '^#!/bin/sh'; then sh -n "$file"; fi
done
python3 - <<'PY'
import json, pathlib
for folder in ['src', 'luci-app-abslot/root']:
    for path in pathlib.Path(folder).rglob('*.json'):
        json.loads(path.read_text())
    for path in pathlib.Path(folder).rglob('*.py'):
        compile(path.read_bytes(),str(path),'exec')
PY
bash luci-app-abslot/test.sh
bash scripts/test-profiles.sh
