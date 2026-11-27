#!/bin/sh
# Snapshot-local virtual pose. Original provider registry/cache remains intact.
set -eu
base=/tmp/n00-qemu-orientation
user_env="HOME=/home/user USER=user LOGNAME=user DISPLAY=:9 DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/n00-shell-session-bus CONTEXT_PROVIDERS=$base/providers"
get_value() {
    su user -c "$user_env dbus-send --session --print-reply --reply-timeout=$2 --dest=org.harmattan.QemuOrientation /org/maemo/contextkit/$1 org.maemo.contextkit.Property.Get"
}
remaining_timeout_ms() {
    perl -MTime::HiRes=time -e '
        my $rem = $ARGV[0] - time;
        exit 1 if $rem <= 0;
        my $ms = int($rem * 1000);
        $ms = 1 if $ms < 1;
        $ms = 2000 if $ms > 2000;
        printf "%d\n", $ms;
    ' "$deadline"
}
edge=${2:-}
case "$edge" in top|left|bottom|right) ;; *) echo 'Expected top, left, bottom or right' >&2; exit 2 ;; esac
wait_budget=${N00_ORIENTATION_WAIT_SECONDS:-30}
deadline=$(perl -MTime::HiRes=time -e '
    my $b = shift @ARGV;
    exit 2 unless defined($b) && $b =~ /\A(?:[1-9][0-9]*|0?\.[0-9]+|[1-9][0-9]*\.[0-9]+)\z/ && $b > 0 && $b <= 30;
    printf "%.6f\n", time + $b;
' "$wait_budget") || { echo 'Invalid orientation wait budget' >&2; exit 2; }
case ${1:-} in
    start)
        test ! -e "$base"
        test -f /tmp/n00-orientation-provider
        mkdir -m 0755 "$base" "$base/providers"
        cp /usr/share/contextkit/providers/*.context "$base/providers/"
        # A private XML registry avoids modifying or invalidating cache.cdb.
        perl -0777 -i -pe 'BEGIN { $n=0; } $n += s{<key name="(?:Screen[.]TopEdge|Position[.]IsFlat)"/>}{}g; END { die "unexpected orientation declarations" unless $n == 2; }' "$base/providers/com.nokia.SensorService.context"
        printf '%s\n' '<?xml version="1.0"?>' \
            '<provider xmlns="http://contextkit.freedesktop.org/Provider" bus="session" service="org.harmattan.QemuOrientation">' \
            '  <key name="Screen.TopEdge"/>' '  <key name="Position.IsFlat"/>' '</provider>' \
            > "$base/providers/org.harmattan.QemuOrientation.context"
        chmod 0644 "$base/providers/"*.context
        cp /tmp/n00-orientation-provider "$base/provider"
        chmod 0755 "$base/provider"
        mkfifo "$base/control"
        touch "$base/provider.log"
        chown user "$base/control" "$base/provider.log"
        chmod 0600 "$base/control" "$base/provider.log"
        provider_pid=$(su user -c "$user_env sh -c 'exec 3<>$base/control; exec $base/provider $edge <&3' >$base/provider.log 2>&1 & echo \$!")
        case "$provider_pid" in ''|*[!0-9]*) exit 1 ;; esac
        printf '%s\n' "$provider_pid" > "$base/pid"
        ;;
    set)
        test -p "$base/control"
        kill -0 "$(cat "$base/pid")"
        printf '%s\n' "$edge" > "$base/control"
        ;;
    inspect) ;;
    *) echo 'Expected start, set or inspect' >&2; exit 2 ;;
esac
provider_pid=$(cat "$base/pid")
if [ "$1" = start ]; then
    perl -MTime::HiRes=time,sleep -e '
        my ($pid, $expected_exe, $log_path, $edge, $deadline) = @ARGV;
        my $probe_end = time + 2;
        $probe_end = $deadline if $deadline < $probe_end;
        while (time < $probe_end) {
            exit 1 unless kill 0, $pid;
            my $exe = readlink("/proc/$pid/exe");
            if (defined($exe) && $exe eq $expected_exe) {
                if (!-f $log_path) { exit 0; }
                if (open(my $in, "<", $log_path)) {
                    my $last = "";
                    while (my $line = <$in>) {
                        $last = $line if $line =~ /^N00_ORIENTATION_VALUE /;
                    }
                    close $in;
                    exit 0 if $last eq "N00_ORIENTATION_VALUE edge=$edge flat=0\n";
                }
            }
            sleep 0.02;
        }
    ' "$provider_pid" "$base/provider" "$base/provider.log" "$edge" "$deadline" || true
fi
test "$(readlink "/proc/$provider_pid/exe")" = "$base/provider"
ready=0
max_attempts=10
retry_sleep=1
if [ "$1" = start ]; then
    max_attempts=50
    retry_sleep=0.2
fi
attempt=0
while [ "$attempt" -lt "$max_attempts" ]; do
    reply_timeout_ms=$(remaining_timeout_ms) || break
    attempt=$((attempt + 1))
    kill -0 "$provider_pid"
    if get_value Screen/TopEdge "$reply_timeout_ms" > "$base/topedge.reply" 2>/dev/null &&
            grep -q "variant.*string \"$edge\"" "$base/topedge.reply"; then
        ready=1
        break
    fi
    perl -MTime::HiRes=time,sleep -e '
        my ($deadline, $step) = @ARGV;
        my $rem = $deadline - time;
        exit 1 if $rem <= 0;
        sleep($rem < $step ? $rem : $step);
    ' "$deadline" "$retry_sleep" || break
done
test "$ready" = 1
printf 'N00_ORIENTATION_EXPECT edge=%s provider=org.harmattan.QemuOrientation\n' "$edge"
printf 'N00_ORIENTATION_TOP_EDGE_BEGIN\n'
cat "$base/topedge.reply"
printf 'N00_ORIENTATION_TOP_EDGE_END\nN00_ORIENTATION_IS_FLAT_BEGIN\n'
flat_timeout_ms=$(remaining_timeout_ms)
get_value Position/IsFlat "$flat_timeout_ms"
printf 'N00_ORIENTATION_IS_FLAT_END\n'
provider_pid=$(cat "$base/pid")
printf 'N00_ORIENTATION_PROCESS %s\n' "$provider_pid"
sed -n '1,8p' "/proc/$provider_pid/status"
readlink "/proc/$provider_pid/exe"
md5sum "$base/provider" "/proc/$provider_pid/exe"
test ! -e "$base/providers/cache.cdb"
printf 'N00_ORIENTATION_ORIGINAL_REGISTRY\n'
md5sum /usr/share/contextkit/providers/com.nokia.SensorService.context /usr/share/contextkit/providers/cache.cdb
printf 'N00_ORIENTATION_READY %s\n' "$edge"
