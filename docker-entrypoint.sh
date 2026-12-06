#!/bin/sh
# Starts as root, makes sure the data folder belongs to PUID:PGID, then drops to that user.
# Works with a missing, root-owned or wrongly-owned bind mount.
set -e

DATA_DIR="${DATA_DIR:-/data}"
PUID="${PUID:-1000}"
PGID="${PGID:-1000}"

say() { echo "pocket-sync: $*"; }

if [ "$(id -u)" = "0" ]; then
    mkdir -p "$DATA_DIR"
    # Only touch what's wrong, so restarts stay fast on a big library
    wrong=$(find "$DATA_DIR" \( ! -user "$PUID" -o ! -group "$PGID" \) -print 2>/dev/null | head -n 1)
    if [ -n "$wrong" ]; then
        say "setting owner of $DATA_DIR to $PUID:$PGID"
        find "$DATA_DIR" \( ! -user "$PUID" -o ! -group "$PGID" \) -exec chown -h "$PUID:$PGID" {} + \
            || say "warning: could not change some owners (NFS/SMB share?)"
    fi
    if [ -n "$INBOX_DIR" ]; then
        mkdir -p "$INBOX_DIR" && chown "$PUID:$PGID" "$INBOX_DIR" 2>/dev/null || true
    fi
    if ! setpriv --reuid="$PUID" --regid="$PGID" --clear-groups -- sh -c "touch '$DATA_DIR/.write-test' && rm -f '$DATA_DIR/.write-test'" 2>/dev/null; then
        say "error: $DATA_DIR is not writable by $PUID:$PGID. Set PUID/PGID to the owner of your data folder, or fix its permissions on the host." >&2
        exit 1
    fi
    export HOME=/tmp
    exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups -- "$@"
fi

# Started as a non-root user (e.g. a "user:" line in docker-compose.yml): can't fix ownership.
if ! mkdir -p "$DATA_DIR" 2>/dev/null || ! touch "$DATA_DIR/.write-test" 2>/dev/null; then
    say "error: $DATA_DIR is not writable by uid $(id -u)." >&2
    say "Remove the 'user:' line from docker-compose.yml (use PUID/PGID instead) so the container can fix it," >&2
    say "or on the host run: chown -R $(id -u):$(id -g) <your data folder>" >&2
    exit 1
fi
rm -f "$DATA_DIR/.write-test"
exec "$@"
