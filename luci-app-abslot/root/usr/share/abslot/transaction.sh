# Sourced after obtaining the A/B lock. The APK database uses flock on this inode.
exec 8<>/lib/apk/db/lock
flock -n 8 || { echo "APK transaction running" >&2; exit 1; }
case "$0:$1" in
    */appctl:*|*/abctl:install)
        /usr/libexec/abslot-check idle || { echo "Finish or cancel the trial first" >&2; exit 1; } ;;
esac
if [ "$1" = install ] && [ "${0##*/}" = abctl ]; then
    issues=$(/usr/libexec/abslot-check paths) || exit 1
    [ -z "$issues" ] || { echo "Check shared layout: $issues" >&2; exit 1; }
fi
