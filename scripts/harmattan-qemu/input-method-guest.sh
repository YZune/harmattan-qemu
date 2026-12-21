# Sourced by diagnose-shell-guest.sh inside its disposable guest only.
# Uses its UI environment and the original PR1.3 input method and keyboard.
report_input_method() {
    ime_wait_reason=process
    ime_state_sleeps=0
    ime_pid=$(pidof meego-im-uiserver) || return 1
    case "$ime_pid" in ''|*[!0-9]*) return 1 ;; esac
    # Match the statusbar readiness gate: font/theme disk loading can be
    # transiently uninterruptible; do not publish that as a ready checkpoint.
    for ime_state_attempt in 1 2 3 4 5; do
        sed -n '1,8p' "/proc/$ime_pid/status" >/tmp/n00-ime-process.log || return 1
        if grep -q '^State:[[:space:]]*[RS]' /tmp/n00-ime-process.log; then break; fi
        ime_state_sleeps=$((ime_state_sleeps + 1))
        sleep 1
    done
    grep -q '^State:[[:space:]]*[RS]' /tmp/n00-ime-process.log || return 1
    # Only the explicit Linux opt-in checks readiness before library hashes.
    # The default retains the original identity, mapping and D-Bus order.
    if [ "${N00_UI_POLL_READINESS_FIRST:-0}" = 1 ]; then
        ime_wait_reason=mapping
        grep -q '/usr/lib/meego-im-plugins/libmeego-keyboard.so$' "/proc/$ime_pid/maps" || return 1
    fi
    printf '\nN00_IME_BEGIN\nN00_IME_PID %s\n' "$ime_pid"
    cat /tmp/n00-ime-process.log
    if [ "${N00_UI_POLL_READINESS_FIRST:-0}" != 1 ]; then
        readlink "/proc/$ime_pid/exe"
        md5sum /usr/bin/meego-im-uiserver "/proc/$ime_pid/exe" \
            /usr/lib/meego-im-plugins/libmeego-keyboard.so \
            /usr/lib/qt4/plugins/inputmethods/libminputcontext.so
        ime_wait_reason=mapping
        grep -q '/usr/lib/meego-im-plugins/libmeego-keyboard.so$' "/proc/$ime_pid/maps" || return 1
    fi
    printf 'N00_IME_KEYBOARD_MAPPED\n'
    printf 'N00_IME_ARGUMENTS '
    tr '\000' ' ' < "/proc/$ime_pid/cmdline"
    printf '\nN00_IME_OWNER_BEGIN\n'
    ime_wait_reason=owner
    su user -c "$user_env dbus-send --session --print-reply --reply-timeout=2000 --dest=org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus.GetConnectionUnixProcessID string:org.maliit.server" || return 1
    printf 'N00_IME_OWNER_END\nN00_IME_ADDRESS_BEGIN\n'
    ime_wait_reason=address
    su user -c "$user_env dbus-send --session --print-reply --reply-timeout=2000 --dest=org.maliit.server /org/maliit/server/address org.freedesktop.DBus.Properties.Get string:org.maliit.Server.Address string:address" || return 1
    printf 'N00_IME_ADDRESS_END\n'
    if [ "${N00_UI_POLL_READINESS_FIRST:-0}" = 1 ]; then
        readlink "/proc/$ime_pid/exe"
        md5sum /usr/bin/meego-im-uiserver "/proc/$ime_pid/exe" \
            /usr/lib/meego-im-plugins/libmeego-keyboard.so \
            /usr/lib/qt4/plugins/inputmethods/libminputcontext.so
    fi
    printf 'N00_IME_END\n'
}

start_input_method() {
    test -z "$(pidof meego-im-uiserver 2>/dev/null || true)"
    test "$(md5sum /usr/bin/meego-im-uiserver | cut -d ' ' -f 1)" = bf6a04592241f1764a669324a330b0f1
    test "$(md5sum /usr/lib/meego-im-plugins/libmeego-keyboard.so | cut -d ' ' -f 1)" = 3436d74757597eb83207ab86158788c4
    test "$(md5sum /usr/lib/qt4/plugins/inputmethods/libminputcontext.so | cut -d ' ' -f 1)" = 6877d40e5cdba786a62acaaa4ceb20c3
    # MImGraphicsView's original self-composition path repaints the real client
    # pixmap behind disappearing key bubbles. The system-compositor path leaves
    # stale pixels with this raster Xorg. Do not disable bubbles or prediction.
    # No manual-redirection: mcompositor retains ownership of XComposite.
    su user -c "$user_env meego-im-uiserver -use-self-composition -software -local-theme -graphicssystem raster >/tmp/n00-shell-input-method.log 2>&1 &"
    if [ "${N00_UI_READY_WAITS:-0}" = 1 ]; then
        perl -MTime::HiRes=time,sleep -e '
            my $deadline = time + 14;
            my $pid = 0;
            while (time < $deadline) {
                if (!$pid) {
                    my $found = `pidof meego-im-uiserver`;
                    chomp $found;
                    $pid = $found if $found =~ /^[1-9][0-9]*$/;
                } elsif (!-d "/proc/$pid") {
                    exit 1;
                }
                if ($pid) {
                    my ($maps, $unix, $status) = ("", "", "");
                    if (open(my $m, "<", "/proc/$pid/maps")) { local $/; $maps = <$m> || ""; close $m; }
                    if ($maps =~ m{/usr/lib/meego-im-plugins/libmeego-keyboard\.so$}m) {
                        if (open(my $u, "<", "/proc/net/unix")) { local $/; $unix = <$u> || ""; close $u; }
                        if ($unix =~ m{\@/tmp/maliit-server/dbus-}) {
                            if (open(my $s, "<", "/proc/$pid/status")) {
                                for (1 .. 8) { my $l = <$s>; last unless defined $l; $status .= $l; }
                                close $s;
                            }
                            if ($status =~ /^State:\s*[RS]/m) {
                                sleep 0.05;
                                exit 0;
                            }
                        }
                    }
                }
                sleep 0.1;
            }
            exit 1;
        ' || true
    fi
    ime_ready=0
    ime_poll_started=$(date +%s)
    ime_wait_process=0
    ime_wait_mapping=0
    ime_wait_owner=0
    ime_wait_address=0
    ime_poll_state_sleeps=0
    for ime_attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        if report_input_method >/tmp/n00-ime-ready.log 2>&1; then
            ime_poll_state_sleeps=$((ime_poll_state_sleeps + ime_state_sleeps))
            ime_ready=1
            break
        fi
        ime_poll_state_sleeps=$((ime_poll_state_sleeps + ime_state_sleeps))
        case "$ime_wait_reason" in
            process) ime_wait_process=$((ime_wait_process + 1)) ;;
            mapping) ime_wait_mapping=$((ime_wait_mapping + 1)) ;;
            owner) ime_wait_owner=$((ime_wait_owner + 1)) ;;
            address) ime_wait_address=$((ime_wait_address + 1)) ;;
        esac
        sleep 1
    done
    ime_poll_finished=$(date +%s)
    cat /tmp/n00-ime-ready.log
    printf 'N00_IME_POLL_OBSERVATION attempts=%s budget=15 guest_wall_seconds=%s state_sleeps=%s failed_process=%s failed_mapping=%s failed_owner=%s failed_address=%s\n' \
        "$ime_attempt" "$((ime_poll_finished - ime_poll_started))" "$ime_poll_state_sleeps" \
        "$ime_wait_process" "$ime_wait_mapping" "$ime_wait_owner" "$ime_wait_address"
    if [ "$ime_ready" != 1 ]; then tail -80 /tmp/n00-shell-input-method.log; return 1; fi
}

inspect_keyboard_notes() {
    report_input_method || return 1
    notes_pid=$(pidof notes) || return 1
    case "$notes_pid" in ''|*[!0-9]*) return 1 ;; esac
    printf 'N00_NOTES_PID %s\n' "$notes_pid"
    sed -n '1,8p' "/proc/$notes_pid/status"
    md5sum /usr/bin/notes "/proc/$notes_pid/exe"
    tr '\000' '\n' < "/proc/$notes_pid/environ" | grep '^QT_IM_MODULE=MInputContext$' || return 1
    grep -q '/usr/lib/qt4/plugins/inputmethods/libminputcontext.so$' "/proc/$notes_pid/maps" || return 1
    printf 'N00_NOTES_INPUT_CONTEXT_MAPPED\n'
    # Never let the successful database read below hide a failed or partial
    # X11 report.  Capture the inspector status explicitly so it propagates
    # even if this function is called from an environment with set -e off.
    x11_rc=0
    perl /tmp/n00-shell-x11.pl || x11_rc=$?
    if [ "$x11_rc" -ne 0 ]; then
        return "$x11_rc"
    fi
    # The inspector only opens the real Notes database with SQLITE_OPEN_READONLY.
    /tmp/n00-ui-helpers/keyboard-notes-read
}
