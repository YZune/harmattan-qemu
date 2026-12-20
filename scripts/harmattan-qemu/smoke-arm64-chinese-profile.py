#!/usr/bin/env python3
"""On -> off persistent-profile regression for the Chinese GConf session.

Runs the real interactive launcher three times on one private profile:

1. baseline (Chinese off): seeds previous language/layouts and records the
   effective GConf values, persistent-store fingerprint and Home pixels;
2. Chinese on: the optional session must show Chinese Home and use the
   private GConf source without touching the persistent store;
3. Chinese off: the previous language/layouts, persistent store and English
   Home must be exactly what step 1 recorded.

This requires the Cocoa interaction runtime because persistent profiles are
an interactive lifecycle feature. It intentionally drives the normal launcher
and its clean storage-shutdown path; no private profile disk is edited
directly.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time


SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parents[1]


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


display = sibling('smoke-arm64-display')
chinese = sibling('arm64-chinese')

LAUNCHER = SCRIPTS / 'run-arm64-ui.sh'
PREVIOUS = {
    '/meegotouch/i18n/language': 'en',
    '/meegotouch/inputmethods/onscreen/enabled': chinese.SEEDED_LAYOUTS,
}


def run_launcher(stage, output, profile, *, chinese_on, seed=False, timeout=240):
    """Run one interactive profile session, wait for READY, then request sync/exit."""
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['HARMATTAN_USER_PROFILE'] = str(profile)
    env['HARMATTAN_UI_LOCKSCREEN'] = 'off'
    env['HARMATTAN_UI_BOOT_ANIMATION'] = 'off'
    env['HARMATTAN_UI_SKIN'] = 'off'
    env['HARMATTAN_UI_TRACKPAD'] = 'off'
    env['HARMATTAN_UI_GCONF_REPORT'] = '1'
    if chinese_on:
        env['HARMATTAN_UI_CHINESE'] = 'on'
    else:
        env.pop('HARMATTAN_UI_CHINESE', None)
    if seed:
        env['HARMATTAN_UI_GCONF_SEED'] = '1'
    else:
        env.pop('HARMATTAN_UI_GCONF_SEED', None)

    log_path = output / f'{stage}-launcher.log'
    state = {'run_root': None, 'ready': False, 'done': False, 'read_error': None}
    lock = threading.Lock()
    ready_event = threading.Event()
    done_event = threading.Event()
    process = subprocess.Popen(
        ['sh', str(LAUNCHER)], cwd=str(ROOT), env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1)
    log = log_path.open('x')

    def read():
        try:
            for line in process.stdout:
                log.write(line)
                log.flush()
                with lock:
                    if line.startswith('Native UI run artifacts: '):
                        state['run_root'] = Path(line.split(': ', 1)[1].strip())
                    if line.startswith('READY:'):
                        state['ready'] = True
                        ready_event.set()
        except Exception as error:  # pragma: no cover - reported below
            with lock:
                state['read_error'] = repr(error)
        finally:
            log.close()
            done_event.set()

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if ready_event.wait(.2):
                break
            if process.poll() is not None:
                break
        if not state['ready'] or state['run_root'] is None:
            raise RuntimeError(f'{stage}: launcher did not reach READY (exit={process.poll()})')
        with lock:
            run_root = state['run_root']
        request = run_root / 'ui' / 'storage-shutdown.request'
        # The controller polls this file; writing the exact protocol content
        # performs the same sync + clean checkpoint as a Cocoa window close.
        request.write_text('sync\n')
        while time.monotonic() < deadline:
            if done_event.wait(.2):
                break
            if process.poll() is not None:
                break
        if not done_event.wait(5):
            raise RuntimeError(f'{stage}: launcher did not exit after shutdown request')
        code = process.wait(timeout=5)
        if code != 0:
            raise RuntimeError(f'{stage}: launcher exited with status {code}')
        if state['read_error']:
            raise RuntimeError(f'{stage}: launcher log reader failed: {state["read_error"]}')
        if not (run_root / 'ui' / 'ready.json').is_file():
            raise RuntimeError(f'{stage}: ready.json is missing')
        return run_root
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def collect(stage, run_root, output):
    ui = run_root / 'ui'
    ready = json.loads((ui / 'ready.json').read_text())
    settled = ui / 'settled.ppm'
    if not settled.is_file():
        raise ValueError(f'{stage}: settled.ppm is missing')
    frame = display.native_ppm(settled.read_bytes(), 270)
    home = chinese.region_sha(frame, 'home')
    # Preserve the three reviewed Home captures next to the result.
    (output / f'{stage}-home.png').write_bytes((ui / 'settled.png').read_bytes())
    session = ready.get('gconf_session')
    if not isinstance(session, dict):
        raise ValueError(f'{stage}: GConf session evidence is missing')
    if ready.get('chinese', {}).get('enabled') != (stage == 'chinese-on'):
        raise ValueError(f'{stage}: unexpected Chinese mode in ready.json')
    if ready.get('storage', {}).get('persistent') is not True:
        raise ValueError(f'{stage}: profile was not persistent')
    if any(item['exit'] for item in ready.get('phases', {}).values()):
        raise ValueError(f'{stage}: guest shell phases failed')
    return {
        'stage': stage,
        'run': run_root.name,
        'home_sha256': home,
        'gconf_session': session,
        'phases': {name: item['exit'] for name, item in ready.get('phases', {}).items()},
        'profile_state': 'ready',
    }


def check(runs):
    baseline, chinese_on, chinese_off = runs
    # Previous language and keyboard layouts are seeded in the first run.
    for key, value in PREVIOUS.items():
        if baseline['gconf_session']['values'].get(key) != value:
            raise ValueError(f'baseline previous preference was not applied: {key}')
    if baseline['gconf_session']['private_path']:
        raise ValueError('baseline unexpectedly has the private Chinese GConf path')
    if baseline['home_sha256'] != chinese.ENGLISH_HOME_SHA:
        raise ValueError('baseline Home does not match the English pin')
    store = baseline['gconf_session']['store_files']
    # Only the persistent files for the session-owned language/layout keys
    # must stay untouched. A normal desktop session may update unrelated
    # stores (for example the switcher or location settings) on its own.
    relevant = {
        '/etc/osso-af-init/gconf-dir/meegotouch/i18n/%gconf.xml',
        '/etc/osso-af-init/gconf-dir/meegotouch/inputmethods/onscreen/%gconf.xml',
    }
    if not relevant <= set(store):
        raise ValueError('baseline GConf persistent-store fingerprint lacks session files')
    session_store = {path: store[path] for path in relevant}

    if chinese_on['home_sha256'] != chinese.HOME_SHA:
        raise ValueError('Chinese session Home does not match the Chinese pin')
    if chinese_on['gconf_session']['values'] != chinese.GCONF:
        raise ValueError('Chinese GConf values differ')
    if not chinese_on['gconf_session']['private_path']:
        raise ValueError('Chinese session did not use the private GConf path')
    if {path: chinese_on['gconf_session']['store_files'].get(path)
            for path in relevant} != session_store:
        raise ValueError('Chinese session changed the persistent language/layout GConf store')

    if chinese_off['home_sha256'] != chinese.ENGLISH_HOME_SHA:
        raise ValueError('previous English Home was not restored after Chinese off')
    if chinese_off['gconf_session']['private_path']:
        raise ValueError('private GConf path remained after Chinese off')
    if chinese_off['gconf_session']['values'] != baseline['gconf_session']['values']:
        raise ValueError('previous language/keyboard/locale GConf values were not preserved')
    if {path: chinese_off['gconf_session']['store_files'].get(path)
            for path in relevant} != session_store:
        raise ValueError('persistent language/layout GConf store changed across on -> off')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    profile = output / 'profile'
    result = {
        'passed': False,
        'scope': 'same private persistent profile: previous GConf language/keyboard layout -> '
                 'Chinese session -> Chinese off; real interactive launcher, clean storage shutdown; '
                 'not Cocoa UI interaction or Linux persistence',
        'previous': PREVIOUS,
        'english_home_sha256': chinese.ENGLISH_HOME_SHA,
        'chinese_home_sha256': chinese.HOME_SHA,
        'runs': [],
    }
    try:
        baseline_root = run_launcher('baseline', output, profile, chinese_on=False, seed=True)
        result['runs'].append(collect('baseline', baseline_root, output))
        # Check the seed before running Chinese; a failed seed must not be
        # hidden by later assertions.
        for key, value in PREVIOUS.items():
            if result['runs'][0]['gconf_session']['values'].get(key) != value:
                raise ValueError('baseline previous preference was not applied: ' + key)
        print('PASS: baseline profile with previous language and keyboard layouts.', flush=True)

        chinese_root = run_launcher('chinese-on', output, profile, chinese_on=True)
        result['runs'].append(collect('chinese-on', chinese_root, output))
        print('PASS: Chinese session on the same profile.', flush=True)

        off_root = run_launcher('chinese-off', output, profile, chinese_on=False)
        result['runs'].append(collect('chinese-off', off_root, output))
        print('PASS: Chinese off on the same profile.', flush=True)

        check(result['runs'])
        # Each run's interactive-exit record must show a zero QEMU exit.
        for stage, run_root in zip(('baseline', 'chinese-on', 'chinese-off'),
                                   (baseline_root, chinese_root, off_root)):
            exit_data = json.loads((run_root / 'ui' / 'interactive-exit.json').read_text())
            if exit_data.get('qemu_exit') != 0:
                raise ValueError(stage + ': interactive QEMU exit was not zero')
        result['passed'] = True
        print('PASS: Chinese on -> off restores previous language, keyboard layouts and English Home.',
              flush=True)
    except Exception as error:
        result['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        (output / 'chinese-profile-result.json').write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
