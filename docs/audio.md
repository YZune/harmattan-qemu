# Sound output

[简体中文](audio.zh-CN.md) · [Networking](networking.md) · [Building](building.md)

Source launches can send guest PulseAudio clients to the Mac's current default CoreAudio output. This provides a working software path for the guest's original PulseAudio and GStreamer libraries. Sound remains **off by default**.

```sh
# Optional host dependency for source audio output.
brew install pulseaudio

# Automatically enables SDK Ethernet, which carries the audio protocol.
HARMATTAN_UI_AUDIO=pulse sh scripts/harmattan-qemu/run-arm64-ui.sh

# Separate snapshot: original libpulse PCM, GStreamer WAV playback and mute.
sh scripts/harmattan-qemu/run-arm64-ui.sh --audio-diagnostic

# Existing UI regression with the audio service enabled.
HARMATTAN_UI_AUDIO=pulse sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-headless-diagnostic
```

`HARMATTAN_PULSEAUDIO` can select an installed `pulseaudio` executable; its matching `pactl` and `parec` must be beside it. The diagnostic also needs the existing ARM LLVM/debugfs linking prerequisites. A source-built helper links the original guest libraries after checking their pinned hashes. It does not replace those libraries. Previously downloaded previews do not contain this optional host dependency or diagnostic helper.

Each launch owns a separate foreground PulseAudio process, a random loopback TCP port, a private authentication cookie, and temporary runtime/state directories. It loads only the current default output device with recording disabled. It neither starts a login service nor connects to an existing user PulseAudio daemon. Normal exit and failed startup stop only the process created for that run. Changing the Mac's default output device while a session is running requires restarting that session.

The guest session receives `PULSE_SERVER` and its private cookie through the controller. Applications that inherit this environment and use the normal PulseAudio client path can send output over SDK Ethernet. The private server starts at 50% software volume; the Mac's normal volume/mute controls remain available. The diagnostic's short tones are measured through this private output's monitor, never a microphone or other application audio.

Audio-enabled UI launches also start the guest's original OHM resource manager before opening applications. Settings ringtone previews request an audio grant through `libresourceqt` before their GStreamer pipeline starts. The launcher checks the pinned OHM executable, live process and ownership of both policy services. Original rules and libraries stay in place; startup fails explicitly if the service cannot become ready. The standalone PCM/WAV diagnostic does not exercise this application resource request.

Audio-enabled UI launches mount the guest's internal media partition at an empty `/home/user/MyDocs` using the original vfat entry in `/etc/fstab`. The original Music file handler can then play MP3 files there.

## Original Music library

Enable the original media index for a disposable PR1.3 UI session and open **Music** from Home.

```sh
HARMATTAN_UI_MEDIA_LIBRARY=on sh scripts/harmattan-qemu/run-arm64-ui.sh

# Add the private audio output when playing tracks.
HARMATTAN_UI_MEDIA_LIBRARY=on HARMATTAN_UI_AUDIO=pulse sh scripts/harmattan-qemu/run-arm64-ui.sh
```

D-Bus resolves the Aegis token names when the session bus starts. This mode loads the original Aegis configuration first and mounts MyDocs. Once Home is stable, the launcher starts the original Tracker store and file miner and checks their D-Bus ownership before releasing input. The mode uses the original D-Bus policy and media database. It is off by default and covers media indexing on the pinned PR1.3 rescue runtime.

Place tracks in `/home/user/MyDocs/Music` on the guest. If the tracks do not appear in an already open Music window, reopen it after Tracker has indexed the files.

## Coverage

See the [audio validation record](audio-validation.json) for actual results. The checks distinguish original libpulse PCM, original GStreamer `filesrc → wavparse → audioconvert → audioresample → pulsesink`, and the existing UI regression. The output monitor verifies duration, frequency, level and equal stereo channels; it does not establish acoustic quality or hardware latency.

This route bypasses the guest's incomplete McBSP/DAC33/ALSA hardware path. It does not emulate physical speaker routing, telephony, Bluetooth, microphone input or Nokia's full PulseAudio policy modules. Applications that explicitly connect to the retail Unix socket, require Nokia policy extensions, or depend on missing device services may still fail. Arbitrary codecs, long playback, device switching and end-to-end audible assessment require their own validation.

The [ringtone record](ringtone-validation.json) separately covers original Settings → Sounds and vibration → Ringtone → Nokia tune: the original MP3 preview produced about 12.9 seconds of non-silent CoreAudio output, and tapping the same tone stopped its stream. It also records 294 host tests and the audio-enabled Home/Notes/keyboard/Calculator/transition regression. The application evidence uses headless QMP taps, not physical Cocoa input or an acoustic recording.

The underlying host modules are documented in the [PulseAudio CoreAudio source](https://github.com/pulseaudio/pulseaudio/blob/v17.0/src/modules/macosx/module-coreaudio-device.c); the optional package is the [Homebrew PulseAudio formula](https://formulae.brew.sh/formula/pulseaudio).
