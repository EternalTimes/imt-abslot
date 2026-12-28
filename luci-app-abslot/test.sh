#!/bin/bash
# Run in WSL. No router access or real package transactions.
set -euo pipefail
source_dir=$(cd "$(dirname "$0")/root" && pwd)
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
cd "$temp"
cat > check <<'EOF'
#!/bin/sh
case "$1" in
    idle) test ! -e trial ;;
    paths) if test -e broken; then echo /data; fi ;;
    *) exit 1 ;;
esac
EOF
cat > apk <<'EOF'
#!/bin/sh
if [ "$1" = --simulate ]; then
    if [ "$3" = indirect ]; then echo '(1/2) Upgrading mihomo-alpha (1 -> 2)'; fi
else
    echo "$*" > transaction
fi
EOF
chmod +x apk check
sed 's|/usr/bin/apk|./apk|g;s|/usr/libexec/abslot-check|./check|g' "$source_dir/usr/libexec/abslot-apk" > wrapper
sed 's|/lib/apk/db/lock|./lock|g;s|/usr/libexec/abslot-check|./check|g' "$source_dir/usr/share/abslot/transaction.sh" > guard
if grep -Eq '/usr/bin/apk|/lib/apk/db/lock' wrapper guard; then exit 1; fi
reject() {
    if "$@" 2>reason; then echo "Unexpected success $*"; exit 1; fi
    test ! -e transaction
    test -s reason
}
reject sh wrapper apk del htop
reject sh wrapper apk add indirect
reject sh wrapper apk --force-overwrite add test
sh wrapper apk add ordinary
test "$(cat transaction)" = 'add ordinary'
rm transaction
touch trial
reject sh wrapper apk add ordinary
reject sh -ec '. ./guard' /sbin/appctl upgrade
reject sh -ec '. ./guard' /sbin/abctl install
sh -ec '. ./guard' /sbin/abctl accept
rm trial
touch broken
reject sh -ec '. ./guard' /sbin/abctl install
rm broken
sh -ec '. ./guard' /sbin/abctl install
(
    exec 7<>lock
    flock -n 7
    reject sh -ec '. ./guard' /sbin/abctl install
    reject sh -ec '. ./guard' /sbin/appctl upgrade
)
echo 'PASS: protected packages, dependencies, ordinary installs, trial, links, locks'
