#!/bin/bash
# Run the device control script in an isolated tree, using the signed output packages.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
out=$(realpath "$1")
export PATH="$(realpath "$2")/staging_dir/host/bin:$PATH"
public=$(realpath "$3")
sandbox=$(mktemp -d)
trap 'rm -rf -- "$sandbox"' EXIT
cd "$sandbox"
mkdir -p data/apps
echo shared-v2 > data/.imt-layout
sed '/^# Sourced only/,$d;s/^IMT_DISK=auto$/IMT_DISK=vda/' "$src/imt-profile" > profile
. ./profile
[ "$IMT_DISK" != vda ] || { IMT_SEP=''; echo IMT_SEP= >>profile; }
echo "/dev/${IMT_DISK}${IMT_SEP-p}4 $sandbox/data ext4 rw,noatime 0 0" > mounts
sed -e "s|/etc/imt-profile|$sandbox/profile|" -e "s|/data|$sandbox/data|g" -e "s|/proc/mounts|$sandbox/mounts|" \
    -e "s|/var/lock/imt-ab.lock|$sandbox/lock|" -e "s|/etc/imt-ab.pub|$public|" "$src/appctl" > ctl
for package in "$out"/apps/*; do
    name=${package##*/}
    mkdir -p "data/apps/$name/versions"
    sh ctl install "$name" "$package" > /dev/null
    sh ctl verify "$name" > /dev/null
    echo "$name signed install OK"
done
(
    exec 8>lock
    flock -n 8
    sh ctl verify jq >/dev/null
    if sh ctl remove htop >/dev/null 2>&1; then exit 1; fi
)
echo 'Concurrent read-only preflight and exclusive updates OK'
base=data/apps/htop
original=$(readlink "$base/current")
mv "$base/$original" "$base/versions/older"
ln -sfn versions/older "$base/current"
sh ctl upgrade htop "$out/apps/htop" > /dev/null
test "$(readlink "$base/current")" = "$original"
sh ctl rollback htop > /dev/null
test "$(readlink "$base/current")" = versions/older
sh ctl remove htop > /dev/null
test ! -L "$base/current"
sh ctl rollback htop > /dev/null
test "$(readlink "$base/current")" = versions/older
cp -r "$out/apps/htop" bad
printf broken >> bad/payload.tgz
if sh ctl upgrade htop bad >/dev/null 2>&1; then exit 1; fi
cp "$out/apps/htop/payload.tgz" bad/
printf invalid > bad/manifest.sig
if sh ctl upgrade htop bad >/dev/null 2>&1; then exit 1; fi
sed "s/^IMT_APP=.*/IMT_APP=other-board/" profile > other-profile
sed "s|$sandbox/profile|$sandbox/other-profile|" ctl > other-ctl
if sh other-ctl upgrade htop "$out/apps/htop" >/dev/null 2>&1; then exit 1; fi
if sh ctl upgrade htop "$out/apps/jq" >/dev/null 2>&1; then exit 1; fi
if sh ctl remove jq >/dev/null 2>&1; then exit 1; fi
test "$(readlink "$base/current")" = versions/older
echo 'Switch, rollback, disable, restore and rejection tests OK'
