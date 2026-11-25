#!/bin/sh
# Sourced by the PR1.3 UI bootstrap in a disposable guest.

verify_media_input() {
    /usr/bin/perl -MDigest::SHA -e '
        my ($path, $expected) = @ARGV;
        my $digest = Digest::SHA->new(256);
        $digest->addfile($path, "b");
        die "Unexpected original media input: $path\n"
            unless $digest->hexdigest eq $expected;
    ' "$1" "$2"
}

load_original_media_credentials() {
    verify_media_input /usr/bin/aegis-loader 852280d9a6ffbb1ea6128e7343130cd3cddd741c6d4a35fb2753c50b3d0a45c8
    verify_media_input /var/lib/aegis/restok/restok.conf c46f46bbf260c5cc895695d84d9792447e37dec0a73a6a8f48a712a86f29b42f
    verify_media_input /usr/bin/dbus-daemon c91d27f5e2ec397719afb8aae1ee746c9a82b472be42cd6f81334d1678abf782
    verify_media_input /etc/dbus-1/session.conf 07d960d809b6d570f8924638956993c26ea4a2c8e3104ff49f3f14870c54b4c0
    verify_media_input /etc/dbus-1/session.d/aegis.tracker.conf 36c5d324fbe522d5ef6f51f9b53a10c0359c9aa13772fec01c47cdd91d57394f
    verify_media_input /usr/lib/tracker/tracker-store fa51d39ca10302af9998d548062674565fd8155b254a4ef3caab2b46cb0000cb
    verify_media_input /usr/lib/tracker/tracker-miner-fs c9375f893975c767b0b00d85e9609df4d42dcd6858c937d2a94678d196679bb6

    if ! grep -q '^securityfs /sys/kernel/security securityfs ' /proc/mounts; then
        mount -t securityfs securityfs /sys/kernel/security
    fi
    # D-Bus resolves the resource-token names while parsing the session policy.
    /usr/bin/aegis-loader >/tmp/n00-media-aegis.log 2>&1
    for media_token in tracker::tracker TrackerReadAccess TrackerWriteAccess; do
        awk -v token="$media_token" '$2 == token { found = 1 } END { exit !found }' \
            /sys/kernel/security/restok/tokens || {
            echo "Missing original media credential: $media_token" >&2
            return 1
        }
    done
}

media_service_pid() {
    su user -c "$user_env dbus-send --session --print-reply --reply-timeout=1000 \
        --dest=org.freedesktop.DBus /org/freedesktop/DBus \
        org.freedesktop.DBus.GetConnectionUnixProcessID string:$1" 2>/dev/null |
        sed -n 's/^[[:space:]]*uint32 //p'
}

start_original_media_library() {
    grep -q '^/dev/mmcblk0p1 /home/user/MyDocs vfat ' /proc/mounts || {
        echo 'Original MyDocs media partition is unavailable' >&2
        return 1
    }
    su user -c "$user_env dbus-send --session --print-reply --reply-timeout=12000 \
        --dest=org.freedesktop.DBus /org/freedesktop/DBus \
        org.freedesktop.DBus.StartServiceByName string:org.freedesktop.Tracker1 uint32:0"
    su user -c "$user_env dbus-send --session --print-reply --reply-timeout=12000 \
        --dest=org.freedesktop.Tracker1 /org/freedesktop/Tracker1/Status \
        org.freedesktop.Tracker1.Status.Wait"
    media_store_pid=$(media_service_pid org.freedesktop.Tracker1)
    case "$media_store_pid" in ''|*[!0-9]*) return 1 ;; esac
    test "$(readlink "/proc/$media_store_pid/exe")" = /usr/lib/tracker/tracker-store

    su user -c "$user_env exec /usr/lib/tracker/tracker-miner-fs >/tmp/n00-media-miner.log 2>&1 &"
    for media_attempt in 1 2 3 4 5 6 7 8 9 10 11 12; do
        media_miner_pid=$(media_service_pid org.freedesktop.Tracker1.Miner.Files)
        case "$media_miner_pid" in
            ''|*[!0-9]*) sleep 1 ;;
            *) break ;;
        esac
    done
    case "$media_miner_pid" in ''|*[!0-9]*) return 1 ;; esac
    test "$(readlink "/proc/$media_miner_pid/exe")" = /usr/lib/tracker/tracker-miner-fs
    printf 'N00_MEDIA_LIBRARY_READY %s %s\n' "$media_store_pid" "$media_miner_pid"
}
