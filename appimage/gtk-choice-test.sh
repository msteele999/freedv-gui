#!/bin/bash
# gtk-choice-test.sh <AppImage> <system|bundled> [VAR=value...]
# Extract into isolated configuration, then require 15 seconds of GUI life.
# Bound the entire display/startup/shutdown operation; keep failures for review.
set -eu
if [ "$#" -lt 2 ]; then
    echo "usage: $0 <AppImage> <system|bundled> [VAR=value...]" >&2
    exit 2
fi
APPIMAGE="$(realpath "$1")"
WANT="$2"
shift 2
case "$WANT" in
    system) EXPECTED="Using the system's GTK";;
    bundled) EXPECTED="Using the bundled GTK";;
    *) echo "Expected GTK must be system or bundled" >&2; exit 2;;
esac
command -v timeout > /dev/null || { echo "GNU timeout is required" >&2; exit 1; }
WORK="$(mktemp -d)"
echo "GTK smoke-test evidence: $WORK"
cd "$WORK"
if timeout --signal=TERM --kill-after=5s 60s "$APPIMAGE" --appimage-extract > extract.log 2>&1; then
    :
else
    result=$?
    cat extract.log
    echo "FAIL: AppImage extraction failed (exit $result); evidence retained in $WORK" >&2
    exit "$result"
fi
[ -x squashfs-root/AppRun ] || { echo "FAIL: extracted AppRun is missing" >&2; exit 1; }

diagnose_dependencies() {
    if [ -f squashfs-root/usr/bin/freedv ]; then
        # Diagnostics are best effort and bounded; retain the original failure.
        timeout --kill-after=2s 10s env \
            LD_LIBRARY_PATH="$WORK/squashfs-root/usr/lib/fallback:$WORK/squashfs-root/usr/lib" \
            ldd "$WORK/squashfs-root/usr/bin/freedv" || true
    fi
}

# timeout manages the process group (including Xvfb and FreeDV), escalating
# from TERM to KILL. A hung shutdown cannot hold CI indefinitely or pass.
if timeout --signal=TERM --kill-after=5s 45s \
    env "$@" HOME="$WORK" XDG_CONFIG_HOME="$WORK/.config" NO_AT_BRIDGE=1 \
    xvfb-run -a -s "-screen 0 1280x900x24" bash -c '
        "$1/squashfs-root/AppRun" > "$1/log" 2>&1 &
        pid=$!
        sleep 15
        if ! kill -0 "$pid" 2> /dev/null; then
            echo stopped > "$1/status"
            wait "$pid" || true
            exit 1
        fi
        echo running > "$1/status"
        kill -TERM "$pid" 2> /dev/null || true
        status=0
        wait "$pid" || status=$?
        case "$status" in 0|143) exit 0;; *) exit "$status";; esac
    ' _ "$WORK"; then
    :
else
    result=$?
    [ ! -f log ] || cat log
    diagnose_dependencies
    echo "FAIL: GTK startup/shutdown failed (exit $result); evidence retained in $WORK" >&2
    exit "$result"
fi
sed '/ INFO /d' log
if ! grep -q "$EXPECTED" log; then
    echo "FAIL: FreeDV did not use $WANT GTK; evidence retained in $WORK" >&2
    exit 1
fi
if [ "$(cat status)" != running ]; then
    echo "FAIL: FreeDV stopped; evidence retained in $WORK" >&2
    exit 1
fi
echo "PASS: FreeDV runs with the $WANT GTK"
rm -rf "$WORK"
