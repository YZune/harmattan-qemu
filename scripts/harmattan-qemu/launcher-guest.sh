# Sourced by diagnose-shell-guest.sh when N00_UI_LAUNCHER=original.
# Restores the pinned PR1.3 invoker and starts the original applauncherd
# with a session-local, verified launch adapter. Never edits the rootfs image.

launcher_backup='/usr/local/libexec/harmattan-qemu/invoker.applauncherd'
launcher_compat='/tmp/n00-ui-helpers/n00-launcher-compat.so'
launcher_log='/tmp/n00-shell-launcher.log'
launcher_compat_log='/tmp/n00-launcher-compat.log'
launcher_invoker_md5=f9c75ad7bc5f22c1841260aa26834299

launcher_md5() {
    md5sum "$1" | cut -d ' ' -f 1
}

launcher_check_component() {
    if [ "$(launcher_md5 "$1")" != "$2" ]; then
        echo "N00_LAUNCHER_COMPONENT_MISMATCH $1" >&2
        return 1
    fi
}

launcher_patch_exec_file() {
    launcher_exec_file=$1
    launcher_exec_app=$2
    launcher_exec_pattern=$3
    grep -q -- '-local-theme' "$launcher_exec_file" && return 0
    sed -e "$launcher_exec_pattern" "$launcher_exec_file" > /tmp/n00-launcher-desktop.tmp
    chown 0:0 /tmp/n00-launcher-desktop.tmp
    chmod 0644 /tmp/n00-launcher-desktop.tmp
    mv /tmp/n00-launcher-desktop.tmp "$launcher_exec_file"
    grep -q -- '-local-theme' "$launcher_exec_file"
    ! grep -q -- '-graphicssystem' "$launcher_exec_file"
    grep -q -- "--type=m /usr/bin/$launcher_exec_app" "$launcher_exec_file"
}

# Install the original invoker only into this disposable snapshot, verify the
# pinned launch-chain files, and create the runtime paths they expect as user.
prepare_original_launcher() {
    test -f "$launcher_backup"
    launcher_check_component "$launcher_backup" "$launcher_invoker_md5"
    launcher_current=$(launcher_md5 /usr/bin/invoker)
    case "$launcher_current" in
        "$launcher_invoker_md5") ;;
        *)
            if grep -q '^# HARMATTAN_QEMU_DIRECT_INVOKER$' /usr/bin/invoker; then
                cp -p "$launcher_backup" /usr/bin/invoker
            else
                echo 'N00_LAUNCHER_UNEXPECTED_INVOKER' >&2
                return 1
            fi ;;
    esac
    chown 0:0 /usr/bin/invoker
    chmod 0755 /usr/bin/invoker
    launcher_check_component /usr/bin/invoker "$launcher_invoker_md5"
    launcher_check_component /usr/bin/applauncherd 19d0f7727b04bc448de3540082888be3
    launcher_check_component /usr/bin/applauncherd.bin 31de2c9687cac555611d4d22092f4bce
    launcher_check_component /usr/bin/single-instance acbf81d7f95c9c6c96b5aafba099a0d8
    launcher_check_component /usr/lib/applauncherd/libapplauncherd.so 081995efe8f0169263f598a10a837e2f
    launcher_check_component /usr/lib/applauncherd/libmbooster.so b60712d869869662e211ff25a4e202f7
    launcher_check_component /usr/lib/applauncherd/libebooster.so 38cc63e12ebc3dfedb09ee9ff6d1b514
    launcher_check_component /usr/lib/applauncherd/libqtbooster.so cde57ee0b48e233d3493f26460fb74e9
    launcher_check_component /usr/lib/applauncherd/libqdeclarativebooster.so 00ccb6b4f7be59665f27f7912b0a20b5
    test -f "$launcher_compat"
    chmod 0755 "$launcher_compat"
    # This stage keeps the established QEMU raster/local-theme path. Shared
    # theme is the next stage; the same flags used by the direct invoker are
    # appended to the two snapshot-local desktop entries only.
    # Home may dispatch through the .desktop entry or the D-Bus service that
    # shares X-Maemo-Service; both original Exec lines must carry the same
    # snapshot-local local-theme argument.
    # The Qt graphics system comes from QT_GRAPHICSSYSTEM=raster in the
    # applauncherd environment instead of a -graphicssystem argument: that
    # argument makes MComponentCache drop the prewarmed MApplication, and the
    # recreated QApplication leaves the QDBus connection's socket notifiers on
    # the destroyed prewarm event dispatcher (the new input context then never
    # receives its Maliit address lookup reply).  With raster in the
    # environment the prewarmed MApplication is reused, keeping QDBus dispatch
    # and the input context connection alive.
    # The original invoker would publish the stock MeeGoTouch splash
    # (--splash ...) to the compositor, whose unadapted splash path blacks the
    # screen until the boosted app paints.  Splash belongs to the later stage,
    # so the snapshot-local Exec lines drop the splash arguments; the rest of
    # the original launch contract is untouched.
    launcher_patch_exec_file /usr/share/applications/calc.desktop calc \
        's|^Exec=/usr/bin/invoker |Exec=/usr/bin/invoker --single-instance --wait-term |; s| --splash [^ ]*||; s|\(/usr/bin/calc\)$|\1 -local-theme|; /^X-Maemo-Service=/d'
    launcher_patch_exec_file /usr/share/dbus-1/services/com.nokia.calc.service calc \
        's| --splash [^ ]*||; s|\(/usr/bin/calc\)$|\1 -local-theme|'
    launcher_patch_exec_file /usr/share/applications/notes.desktop notes \
        's|^Exec=/usr/bin/invoker |Exec=/usr/bin/invoker --single-instance |; s|\(/usr/bin/notes\) -showWindow|\1 -local-theme -showWindow|; /^X-Maemo-Method=/d'
    launcher_patch_exec_file /usr/share/dbus-1/services/com.nokia.notes.service notes \
        's| --splash=[^ ]*||; s| --splash-landscape=[^ ]*||; s|\(/usr/bin/notes\)$|\1 -local-theme -showWindow|'
    mkdir -p /var/run/single-instance-locks
    chown 29999:29999 /var/run/single-instance-locks
    chmod 0700 /var/run/single-instance-locks
    : > /var/run/applauncherd.lock
    chown 29999:29999 /var/run/applauncherd.lock
    chmod 0600 /var/run/applauncherd.lock
    rm -f /tmp/boostm /tmp/boostq /tmp/booste /tmp/boostd
    printf '\nN00_LAUNCHER_PREPARED\n'
}

report_launcher_process() {
    launcher_role=$1
    launcher_pid=$2
    printf 'N00_LAUNCHER_PROCESS_BEGIN role=%s pid=%s\n' "$launcher_role" "$launcher_pid"
    sed -n '1,10p' "/proc/$launcher_pid/status"
    printf 'N00_LAUNCHER_EXE %s\n' "$(readlink "/proc/$launcher_pid/exe" 2>/dev/null || true)"
    md5sum "/proc/$launcher_pid/exe" 2>/dev/null || true
    grep -E ' /usr/bin/(applauncherd\.bin|single-instance|calc|notes)$| /usr/lib/applauncherd/lib[a-z]+booster\.so$| /usr/lib/applauncherd/libapplauncherd\.so$| /usr/lib/libQt(Core|Gui|Declarative)\.so\.4(\.[0-9.]+)?$| /usr/lib/libmeegotouch(core|views|widgets)\.so\.0(\.[0-9.]+)?$' "/proc/$launcher_pid/maps" 2>/dev/null || true
    printf 'N00_LAUNCHER_PROCESS_END\n'
}

# Emit everything the host needs to prove the original service and every
# current app/invoker identity. Called inside each Calculator/Notes block so
# the role, PID, executable/maps and compat events stay tied to that stage.
report_launcher_state() {
    printf '\nN00_LAUNCHER_STATE_BEGIN\n'
    printf 'N00_LAUNCHER_MODE original\n'
    for launcher_file in /usr/bin/applauncherd /usr/bin/applauncherd.bin /usr/bin/invoker \
            /usr/bin/single-instance /usr/lib/applauncherd/libapplauncherd.so \
            /usr/lib/applauncherd/libmbooster.so /usr/lib/applauncherd/libebooster.so \
            /usr/lib/applauncherd/libqtbooster.so \
            /usr/lib/applauncherd/libqdeclarativebooster.so /usr/bin/calc /usr/bin/notes; do
        md5sum "$launcher_file"
    done
    for launcher_socket in /tmp/boostm /tmp/boostq /tmp/booste /tmp/boostd; do
        if [ -S "$launcher_socket" ]; then printf 'N00_LAUNCHER_SOCKET %s\n' "$launcher_socket"; fi
    done
    for launcher_exec in /usr/share/applications/calc.desktop \
            /usr/share/applications/notes.desktop \
            /usr/share/dbus-1/services/com.nokia.calc.service \
            /usr/share/dbus-1/services/com.nokia.notes.service; do
        grep '^Exec=' "$launcher_exec" | sed "s|^|N00_LAUNCHER_DESKTOP $launcher_exec |"
    done
    # applauncherd forks a fresh booster when an app takes over one; briefly
    # the new child still carries the daemon task name (applauncherd.bi) before
    # it is renamed booster-*.  Wait a bounded moment for that transient name so
    # the snapshot does not misreport it as a second daemon.
    launcher_settle=0
    while [ "$launcher_settle" -lt 20 ]; do
        launcher_named=0
        for launcher_proc in /proc/[0-9]*; do
            launcher_exe=$(readlink "$launcher_proc/exe" 2>/dev/null || true)
            [ "$launcher_exe" = /usr/bin/applauncherd.bin ] || continue
            launcher_comm=$(sed -n 's/^Name:[[:space:]]*//p' "$launcher_proc/status" 2>/dev/null | head -1)
            case "$launcher_comm" in applauncherd*) launcher_named=$((launcher_named + 1)) ;; esac
        done
        [ "$launcher_named" -le 1 ] && break
        launcher_settle=$((launcher_settle + 1))
        sleep 0.1
    done
    for launcher_proc in /proc/[0-9]*; do
        [ -d "$launcher_proc" ] || continue
        launcher_pid=${launcher_proc#/proc/}
        launcher_exe=$(readlink "$launcher_proc/exe" 2>/dev/null || true)
        [ -n "$launcher_exe" ] || continue
        case "$launcher_exe" in
            /usr/bin/applauncherd.bin)
                # Linux 2.6.32 has no /proc/<pid>/comm; Name in status is the
                # same 15-character task name.
                launcher_comm=$(sed -n 's/^Name:[[:space:]]*//p' "$launcher_proc/status" 2>/dev/null | head -1)
                case "$launcher_comm" in
                    applauncherd*) launcher_role=daemon ;;
                    booster-*) launcher_role=${launcher_comm#booster-} ;;
                    calc) launcher_role=app-calc ;;
                    notes) launcher_role=app-notes ;;
                    *) launcher_role=other ;;
                esac
                report_launcher_process "$launcher_role" "$launcher_pid"
                ;;
            /usr/bin/invoker)
                report_launcher_process invoker "$launcher_pid"
                ;;
        esac
    done
    if [ -f "$launcher_compat_log" ]; then cat "$launcher_compat_log"; fi
    printf 'N00_LAUNCHER_STATE_END\n'
}

start_original_launcher() {
    test "${N00_UI_LAUNCHER:-direct}" = original
    test -f "$launcher_compat"
    test -S /var/run/dbus/system_bus_socket
    test -S /tmp/n00-shell-session-bus
    test -S /var/run/m.mthemedaemon
    test -n "$(pidof meego-im-uiserver 2>/dev/null || true)"
    test -z "$(pidof applauncherd.bin 2>/dev/null || true)"
    test ! -e /tmp/boostm
    rm -f "$launcher_log" "$launcher_compat_log"
    # D-Bus activation starts invoker with DBUS_STARTER_BUS_TYPE and
    # DBUS_STARTER_ADDRESS.  applauncherd does not forward those markers to the
    # boosted app, so a D-Bus-launched app would not recognise its activation
    # launch call.  Supply the session bus markers to the daemon environment so
    # the boosted app sees the same activation context as the direct invoker.
    setsid su user -c "$user_env DBUS_STARTER_BUS_TYPE=session DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus LD_PRELOAD=$launcher_compat QT_GRAPHICSSYSTEM=raster M_FORCE_LOCAL_THEME=1 /usr/bin/applauncherd" </dev/null >"$launcher_log" 2>&1 &
    launcher_attempt=0
    launcher_ready=0
    while [ "$launcher_attempt" -lt 80 ]; do
        if [ -S /tmp/boostm ] && [ -S /tmp/boostq ] && [ -S /tmp/booste ] && [ -S /tmp/boostd ] &&
           [ -n "$(pidof applauncherd.bin 2>/dev/null || true)" ]; then
            launcher_ready=1
            break
        fi
        launcher_attempt=$((launcher_attempt + 1))
        sleep 0.25
    done
    if [ "$launcher_ready" != 1 ]; then
        tail -80 "$launcher_log" 2>/dev/null || true
        return 1
    fi
    # Let the M booster finish Qt prewarm before Home can dispatch an app.
    launcher_wait=0
    while [ "$launcher_wait" -lt 40 ]; do
        if [ -n "$(pidof booster-m 2>/dev/null || true)" ] &&
           grep -q 'libQtGui\.so\.4' "/proc/$(pidof booster-m | cut -d ' ' -f 1)/maps" 2>/dev/null; then
            break
        fi
        launcher_wait=$((launcher_wait + 1))
        sleep 0.25
    done
    printf 'N00_LAUNCHER_START_READY attempts=%s waitticks=%s\n' "$launcher_attempt" "$launcher_wait"
}
