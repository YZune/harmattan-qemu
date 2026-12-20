# Sourced by diagnose-shell-guest.sh when N00_UI_CHINESE=1.
# Applies the PR1.3 Simplified Chinese session selection used by
# harmattan-native and reports the original font, catalog and Sogou evidence.

# GConf is activated on the system bus in PR1.3. Keep the session address for
# clients that also expect it, but never start the daemon with it: gconfd-2
# runs as root before a session bus exists in the Android-native boot.
# Chinese selection lives in a session-private GConf source under /tmp so a
# persistent user profile never keeps the overrides after the option is off.
# gconf_load_source_path() expands $(HOME) with g_get_home_dir(), which is
# /root for this root daemon even when HOME is overridden; the marked
# /root/.gconf.path below is therefore the effective selection.
chinese_gconf_home=/tmp/n00-chinese-gconf
chinese_gconf_marker='# N00_CHINESE_SESSION_GCONF'

chinese_gconf_cleanup() {
    if [ -f /root/.gconf.path ] &&
       [ "$(sed -n '1p' /root/.gconf.path 2>/dev/null || true)" = "$chinese_gconf_marker" ]; then
        rm -f /root/.gconf.path
    fi
}

chinese_gconf() {
    env HOME="$chinese_gconf_home" \
        DBUS_SYSTEM_BUS_ADDRESS=unix:path=/var/run/dbus/system_bus_socket \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/n00-shell-session-bus \
        /usr/bin/gconftool-2 "$@"
}

chinese_resource_check() {
    perl -MDigest::SHA -e '
        my %expected = (
            "usr/lib/meego-imengines/drivers/words/libmeegosogou.so" => "f15332eab15490b2daf40d68795dc09c91e40f599564b891eb4cabe3e95b82b5",
            "usr/share/fonts/nokia/MHei18030C5.ttf" => "5514cb7f3c8b88419eca1a3de78aa06a07234182fd6705e622e8403967764fb5",
            "usr/share/l10n/meegotouch/essentials_zh.qm" => "6ceef9970a0eef11b3686edfbfaafc3c19ffb279790a7a4eee8d48108af8bbf5",
            "usr/share/l10n/meegotouch/home_zh.qm" => "1de605ab0ede20a6de491294feb2dd82ac0d72fd71f5d76a4da8eb81de4e298a",
            "usr/share/l10n/meegotouch/notes_zh.qm" => "d0868888660f51343e178cb89f72f119894011bff533a29d12efc96d42e577bc",
            "usr/share/l10n/meegotouch/calendar_zh.qm" => "30b03b91df702c7ffa6a1aaaf5a6c99571d4e4b809870451660556d342b7b92a",
            "usr/share/l10n/meegotouch/common_zh.qm" => "5ce36a3929e6a4c1c62f4ee109721e9c3be1299dd31ac97792852ffac53c31e1",
            "usr/share/l10n/meegotouch/clock_zh.qm" => "65d4f8e3c5a398e01bae1afc86dd9aa51cfe99469f7f61952812f076b24cf606",
            "usr/share/l10n/meegotouch/date-time_zh.qm" => "5488c03d19acaa4077d3655d917a2a8bd9970888e6c96d1546383c7bded8788b",
            "usr/share/l10n/meegotouch/region_zh.qm" => "faab3380703c92a5e419cb133ea121351745c3f8dbe598dfa844c9958e498a66",
            "usr/share/l10n/meegotouch/synchronization_zh.qm" => "3013dc80a9e9838f2c6bae5ec565ae185e33b6f48da923174fb7afc1ca4df7d2",
            "usr/share/l10n/meegotouch/theme_zh.qm" => "d2e509227189b807484394d1f71083e65603f7d6a2743df57cf24f29fa97ef3a",
            "usr/share/l10n/meegotouch/virtual-keyboard_zh.qm" => "74b72382973db3abc2de8fff32eb42ca671152201ce78d356b329ac139f6ac7f",
            "usr/share/l10n/meegotouch/chinese-input_zh.qm" => "d4b070ae15d6cc562f7ccd8b2ffa8642043698458605130cadf696d5a407435d",
            "usr/share/l10n/meegotouch/text-input-settings_zh.qm" => "1efef719aeb23c7e05c751362b54b01f0dbf09f8509c0cdfa9ea38eafc32aba7",
            "usr/share/l10n/meegotouch/notification_zh.qm" => "c98e9d850c7619ef1aada64f17d7cf5cfe12ebb04e999f19ae73f7e89ce60e5c",
            "usr/share/l10n/meegotouch/status_zh.qm" => "fb82c225e8bc443aa1a006fac1c9775a1f976c507b40b03809a78d4bffd326c7",
            "usr/share/l10n/meegotouch/volume_zh.qm" => "3272a671de7df894869f4863dae59822378bdb5d625fc709f41bf64aeb2c216c",
            "usr/share/meegotouch/virtual-keyboard/layouts/zh_cn_pinyin.xml" => "d6e07597c897926006636a838d0d5ab339758ddd4c4e6d6a3ce8116cf73cf77d",
        );
        my $bad = 0;
        for my $path (sort keys %expected) {
            my $file = "/$path";
            if (!-f $file) {
                print "N00_CHINESE_RESOURCE_MISSING $path\n";
                $bad = 1;
                next;
            }
            my $digest = Digest::SHA->new(256);
            $digest->addfile($file, "b");
            my $hex = $digest->hexdigest;
            print "N00_CHINESE_RESOURCE $path $hex\n";
            $bad = 1 if $hex ne $expected{$path};
        }
        exit($bad ? 1 : 0);
    '
}

# Match harmattan-native's WITH_CHINESE session selection. The catalog name is
# plain "zh"; the locale and date settings use zh_CN.
start_chinese_session() {
    test -S /var/run/dbus/system_bus_socket
    test -S /tmp/n00-shell-session-bus
    printf '\nN00_CHINESE_RESOURCES_BEGIN\n'
    chinese_resource_check
    printf 'N00_CHINESE_RESOURCES_END\n'

    if [ -e /root/.gconf.path ]; then
        echo 'unexpected pre-existing /root/.gconf.path' >&2
        return 1
    fi
    test -z "$(pidof gconfd-2 2>/dev/null || true)"
    rm -rf "$chinese_gconf_home"
    mkdir -p "$chinese_gconf_home/.gconf" "$chinese_gconf_home/.gconfd"
    chmod 0700 "$chinese_gconf_home" "$chinese_gconf_home/.gconf" "$chinese_gconf_home/.gconfd"
    printf 'xml:readwrite:%s/.gconf\n' "$chinese_gconf_home" > "$chinese_gconf_home/.gconf.path"
    {
        printf '%s\n' "$chinese_gconf_marker"
        printf 'xml:readwrite:%s/.gconf\n' "$chinese_gconf_home"
    } > /root/.gconf.path
    chmod 0600 /root/.gconf.path
    env HOME="$chinese_gconf_home" \
        DBUS_SYSTEM_BUS_ADDRESS=unix:path=/var/run/dbus/system_bus_socket \
        /usr/lib/gconf2/gconfd-2 >/tmp/n00-shell-gconf.log 2>&1 &
    chinese_gconf_ready=0
    for chinese_attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        if pidof gconfd-2 >/dev/null 2>&1 &&
           chinese_gconf -g /meegotouch/i18n/language >/dev/null 2>&1; then
            chinese_gconf_ready=1
            break
        fi
        sleep 1
    done
    if [ "$chinese_gconf_ready" != 1 ]; then
        tail -80 /tmp/n00-shell-gconf.log 2>/dev/null || true
        return 1
    fi
    chinese_gconf -t string -s /meegotouch/i18n/language zh
    chinese_gconf -t string -s /meegotouch/i18n/lc_time zh_CN
    chinese_gconf -t string -s /meegotouch/i18n/region zh_CN
    chinese_gconf -t string -s /meegotouch/i18n/lc_numeric zh_CN
    chinese_gconf -t string -s /meegotouch/i18n/lc_monetary zh_CN
    chinese_gconf -t string -s /meegotouch/i18n/lc_collate zh_CN
    chinese_gconf -t string -s /meegotouch/i18n/lc_timeformat24h 24
    # Keep the factory English layout first; the Pinyin layout is the second
    # native entry listed by /etc/meego-input-method-configuration/virtual-keyboard/zh.
    chinese_gconf -t list --list-type=string -s /meegotouch/inputmethods/onscreen/enabled \
        '[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,zh_cn_pinyin.xml]'

    printf '\nN00_CHINESE_SETUP_BEGIN\n'
    for chinese_key in /meegotouch/i18n/language /meegotouch/i18n/lc_time \
            /meegotouch/i18n/region /meegotouch/i18n/lc_numeric \
            /meegotouch/i18n/lc_monetary /meegotouch/i18n/lc_collate \
            /meegotouch/i18n/lc_timeformat24h \
            /meegotouch/inputmethods/onscreen/enabled; do
        chinese_value=$(chinese_gconf -g "$chinese_key" || true)
        printf 'N00_CHINESE_SELECTION %s=%s\n' "$chinese_key" "$chinese_value"
    done
    printf 'N00_CHINESE_SETUP_END\n'
    test -f "$chinese_gconf_home/.gconf/meegotouch/i18n/%gconf.xml"
    test -f "$chinese_gconf_home/.gconf/meegotouch/inputmethods/onscreen/%gconf.xml"
    test "$(chinese_gconf -g /meegotouch/i18n/language)" = zh
    test "$(chinese_gconf -g /meegotouch/i18n/lc_time)" = zh_CN
    test "$(chinese_gconf -g /meegotouch/inputmethods/onscreen/enabled)" = \
        '[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,zh_cn_pinyin.xml]'
}

wait_chinese_notes() {
    perl -MTime::HiRes=time,sleep -e '
        my $deadline = time + 40;
        while (time < $deadline) {
            my $pid = `pidof notes 2>/dev/null`;
            chomp $pid;
            if ($pid =~ /^[1-9][0-9]*$/) {
                print "N00_CHINESE_NOTES_PID $pid\n";
                exit 0;
            }
            sleep 0.1;
        }
        exit 1;
    '
}

report_chinese_state() {
    printf '\nN00_CHINESE_STATE_BEGIN\n'
    if [ -f /root/.gconf.path ] &&
       [ "$(sed -n '1p' /root/.gconf.path 2>/dev/null || true)" = "$chinese_gconf_marker" ] &&
       grep -q "^xml:readwrite:${chinese_gconf_home}/\.gconf$" /root/.gconf.path &&
       [ -f "$chinese_gconf_home/.gconf/meegotouch/i18n/%gconf.xml" ]; then
        printf 'N00_CHINESE_GCONF_SOURCE_ISOLATED 1\n'
    else
        printf 'N00_CHINESE_GCONF_SOURCE_ISOLATED 0\n'
    fi
    printf 'N00_CHINESE_GCONF_BEGIN\n'
    for chinese_key in /meegotouch/i18n/language /meegotouch/i18n/lc_time \
            /meegotouch/i18n/region /meegotouch/i18n/lc_numeric \
            /meegotouch/i18n/lc_monetary /meegotouch/i18n/lc_collate \
            /meegotouch/i18n/lc_timeformat24h \
            /meegotouch/inputmethods/onscreen/enabled; do
        chinese_value=$(chinese_gconf -g "$chinese_key" || true)
        printf '%s=%s\n' "$chinese_key" "$chinese_value"
    done
    printf 'N00_CHINESE_GCONF_END\n'
    printf 'N00_CHINESE_LOCALE_BEGIN\n'
    su user -c "$user_env locale 2>&1" || true
    printf 'N00_CHINESE_LOCALE_END\n'
    printf 'N00_CHINESE_LOCALES_BEGIN\n'
    locale -a 2>/dev/null | tr '\n' ' ' || true
    printf '\nN00_CHINESE_LOCALES_END\n'
    printf 'N00_CHINESE_RESOURCE_BEGIN\n'
    chinese_resource_check || true
    printf 'N00_CHINESE_RESOURCE_END\n'
    printf 'N00_CHINESE_ENV_BEGIN\n'
    for chinese_process in meegotouchhome mcompositor mthemedaemon sysuid meego-im-uiserver notes; do
        for chinese_pid in $(pidof "$chinese_process" 2>/dev/null || true); do
            chinese_lang=$(tr '\000' '\n' < "/proc/$chinese_pid/environ" 2>/dev/null | grep '^LANG=' || true)
            chinese_lcall=$(tr '\000' '\n' < "/proc/$chinese_pid/environ" 2>/dev/null | grep '^LC_ALL=' || true)
            printf 'N00_CHINESE_ENV %s pid=%s %s %s\n' "$chinese_process" "$chinese_pid" \
                "${chinese_lang:-LANG=absent}" "${chinese_lcall:-LC_ALL=absent}"
        done
    done
    printf 'N00_CHINESE_ENV_END\n'
    printf 'N00_CHINESE_FONT_BEGIN\n'
    fc-match -f '%{family}|%{file}\n' 'sans-serif:lang=zh-cn' 2>/dev/null || true
    fc-match -f '%{family}|%{file}\n' 'Nokia Pure Text:lang=zh-cn' 2>/dev/null || true
    # The original fallback face is installed and addressable by its family
    # even though the default sans-serif family resolves to Nokia Pure Text.
    fc-match -s -f '%{family}|%{file}\n' 'sans-serif:lang=zh-cn' 2>/dev/null | head -8 || true
    fc-list :lang=zh 2>/dev/null | head -8 || true
    fc-list :lang=zh file 2>/dev/null | head -8 || true
    printf 'N00_CHINESE_FONT_END\n'
    printf 'N00_CHINESE_ENGINE_BEGIN\n'
    chinese_ime_pid=$(pidof meego-im-uiserver 2>/dev/null | cut -d ' ' -f 1 || true)
    printf 'N00_CHINESE_IME_PID %s\n' "${chinese_ime_pid:-absent}"
    if [ -n "$chinese_ime_pid" ] &&
       grep -q '/usr/lib/meego-imengines/drivers/words/libmeegosogou\.so$' "/proc/$chinese_ime_pid/maps"; then
        printf 'N00_CHINESE_SOGOU_MAPPED 1\n'
    else
        printf 'N00_CHINESE_SOGOU_MAPPED 0\n'
    fi
    printf 'N00_CHINESE_ENGINE_END\n'
    printf 'N00_CHINESE_STATE_END\n'
}
