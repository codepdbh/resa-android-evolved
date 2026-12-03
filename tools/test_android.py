"""Verify the debug build on one authorized Android device and capture app evidence."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
PACKAGE = 'org.touchlab.evolved'
MARKERS = ('NATIVE_SELF_TEST_PASS', 'ANDROID_EVENT_SELF_TEST_PASS')


def result(*command):
    return subprocess.run([str(arg) for arg in command], check=True, capture_output=True, timeout=45).stdout


def query(*command):
    return result(*command).decode('utf-8', errors='replace').strip()


def foreground(device):
    window = query(*device, 'shell', 'dumpsys', 'window')
    return any(PACKAGE in entry for entry in re.findall(r'mCurrentFocus=[^\r\n]+', window))


def launch_self_test(device):
    # Some Android builds restart an already-open app immediately after package replacement.
    for _ in range(2):
        launch = query(*device, 'shell', 'am', 'start', '-S', '-W', '-n', PACKAGE + '/.MainActivity',
                       '--ez', 'self_test', 'true')
        if 'Status: ok' not in launch:
            raise SystemExit('Android did not report a successful activity start')
        lines = ''
        for _ in range(10):
            pid = query(*device, 'shell', f'pidof {PACKAGE} || true')
            if pid.isdigit():
                lines = query(*device, 'logcat', '-d', '--pid=' + pid, '-s', 'TouchLab:I', 'AndroidRuntime:E')
                if 'FATAL EXCEPTION' in lines:
                    raise SystemExit(f'Android self-test failure\n{lines}')
                if all(marker in lines for marker in MARKERS):
                    return pid, lines
            time.sleep(.5)
    raise SystemExit(f'Android self-test markers missing after two launches\n{lines}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial')
    args = parser.parse_args()
    sdk = os.getenv('ANDROID_SDK_ROOT') or os.getenv('ANDROID_HOME')
    sdk = Path(sdk) if sdk else Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk'
    adb = shutil.which('adb') or sdk / 'platform-tools/adb.exe'
    devices = [line.split()[0] for line in query(adb, 'devices').splitlines()[1:] if line.split()[1:2] == ['device']]
    if args.serial is not None:
        devices = [device for device in devices if args.serial == device]
    if len(devices) != 1:
        raise SystemExit('Select one authorized Android device with --serial')
    device = [adb, '-s', devices[0]]
    facts = {name: query(*device, 'shell', 'getprop', prop) for name, prop in {
        'model': 'ro.product.model', 'android': 'ro.build.version.release',
        'api': 'ro.build.version.sdk', 'abi': 'ro.product.cpu.abilist',
    }.items()}
    facts['page_size'] = int(query(*device, 'shell', 'getconf', 'PAGE_SIZE'))
    if 'arm64-v8a' not in facts['abi'].split(','):
        raise SystemExit('ARM64 Android device required')
    apk = DIST / 'Touch-Lab-arm64-debug.apk'
    print(query(*device, 'install', '-r', apk))
    pid, lines = launch_self_test(device)
    target = re.search(r'ADB_TAP_TARGET (\d+) (\d+)', lines)
    if not target or not foreground(device):
        raise SystemExit('The test activity must be in the foreground before injecting the test tap')
    query(*device, 'shell', 'input', 'tap', *target.groups())
    for _ in range(10):
        lines = query(*device, 'logcat', '-d', '--pid=' + pid, '-s', 'TouchLab:I', 'AndroidRuntime:E')
        if 'ADB_TAP_PASS' in lines:
            break
        time.sleep(.2)
    if 'ADB_TAP_PASS' not in lines or 'FATAL EXCEPTION' in lines:
        raise SystemExit('The test tap did not produce a native action')
    if not foreground(device):
        raise SystemExit('The test activity must be in the foreground to capture evidence')
    screenshot = result(*device, 'exec-out', 'screencap', '-p')
    if not screenshot.startswith(b'\x89PNG\r\n\x1a\n') or not foreground(device):
        raise SystemExit('The test activity could not be captured')
    evidence = DIST / 'touch-lab-device.png'
    evidence.write_bytes(screenshot)
    apk_hash = hashlib.sha256(apk.read_bytes()).hexdigest()
    build = json.loads((DIST / 'build-report.json').read_text(encoding='utf-8'))
    if build['packages']['debug']['sha256'] != apk_hash:
        raise SystemExit('Build report does not match the tested debug APK')
    facts.update(app_version=build['version'], apk_sha256=apk_hash,
                 tests={marker: 'pass' for marker in (*MARKERS, 'ADB_TAP_PASS')},
                 foreground=True, screenshot=evidence.name)
    (DIST / 'device-test.json').write_text(json.dumps(facts, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(facts, indent=2))


if __name__ == '__main__':
    main()
