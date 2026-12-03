"""Offline build of the standalone Touch Lab with pinned Android SDK/NDK tools."""

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT / 'android'
DIST = ROOT / 'dist'
ASSETS = ROOT / 'assets'
MIN_API = 26
TARGET_API = 36
BUILD_TOOLS = '36.0.0'
NDK = '29.0.14206865'
PAGE_SIZE = 16384


def run(*command, capture=False):
    result = subprocess.run([str(arg) for arg in command], check=True, text=True, encoding='utf-8',
                            errors='replace', capture_output=capture)
    return result.stdout + result.stderr if capture else None


def java_bin():
    home = os.getenv('JAVA_HOME')
    if home:
        return Path(home) / 'bin'
    settings = run('java', '-XshowSettings:properties', '-version', capture=True)
    match = re.search(r'^\s*java.home = (.+)$', settings, re.MULTILINE)
    if not match:
        raise SystemExit('A JDK with java, javac and keytool is required')
    return Path(match[1].strip()) / 'bin'


def locate():
    sdk_path = os.getenv('ANDROID_SDK_ROOT') or os.getenv('ANDROID_HOME')
    sdk = Path(sdk_path) if sdk_path else Path(os.environ['LOCALAPPDATA']) / 'Android' / 'Sdk'
    bt = sdk / 'build-tools' / BUILD_TOOLS
    ndk_bin = sdk / 'ndk' / NDK / 'toolchains/llvm/prebuilt/windows-x86_64/bin'
    target = sdk / 'platforms' / f'android-{TARGET_API}' / 'android.jar'
    jdk = java_bin()
    for path in (bt / 'aapt2.exe', bt / 'lib/d8.jar', bt / 'lib/apksigner.jar', bt / 'zipalign.exe',
                 ndk_bin / 'clang++.exe', ndk_bin / 'llvm-readelf.exe', target,
                 jdk / 'javac.exe', jdk / 'java.exe', jdk / 'keytool.exe'):
        if not path.is_file():
            raise SystemExit(f'Required tool missing: {path}')
    return bt, ndk_bin, target, jdk


def elf_alignment(readelf, library):
    header = run(readelf, '-h', library, capture=True)
    if not re.search(r'Machine:\s+AArch64\b', header):
        raise ValueError('The native library must be AArch64')
    result = run(readelf, '-Wl', library, capture=True)
    values = [int(line.split()[-1], 16) for line in result.splitlines() if line.strip().startswith('LOAD ')]
    if not values or min(values) < PAGE_SIZE:
        raise ValueError(f'ELF LOAD segments do not meet {PAGE_SIZE}-byte alignment: {values}')
    return values


def same_alignment(apk, zipalign, library_name):
    run(zipalign, '-c', '-P', '16', '4', apk)
    with zipfile.ZipFile(apk) as archive, apk.open('rb') as binary:
        info = archive.getinfo(library_name)
        binary.seek(info.header_offset + 26)
        name_size, extras_size = struct.unpack('<HH', binary.read(4))
        offset = info.header_offset + 30 + name_size + extras_size
        if offset % PAGE_SIZE or info.compress_type != zipfile.ZIP_STORED:
            raise ValueError('Native shared library must be stored and page-aligned in the APK')
    return offset


def append_blob(archive, name, data, compression):
    info = zipfile.ZipInfo(name)
    info.compress_type = compression
    archive.writestr(info, data)


def compile_dex(work, bt, target, jdk):
    # Fresh staging keeps removed Java classes out of incremental builds.
    with tempfile.TemporaryDirectory(prefix='bytecode-', dir=work) as folder:
        stage = Path(folder)
        classes = stage / 'classes'
        classes.mkdir()
        dex = stage / 'dex'
        dex.mkdir()
        run(jdk / 'javac.exe', '--release', '8', '-Xlint:-options', '-encoding', 'UTF-8',
            '-classpath', target, '-d', classes, *sorted((ANDROID / 'src').rglob('*.java')))
        jar = stage / 'classes.jar'
        with zipfile.ZipFile(jar, 'w') as archive:
            for file in sorted(classes.rglob('*.class')):
                append_blob(archive, file.relative_to(classes).as_posix(), file.read_bytes(), zipfile.ZIP_DEFLATED)
        run(jdk / 'java.exe', '-cp', bt / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', MIN_API,
            '--lib', target, '--output', dex, jar)
        return [(file.name, file.read_bytes()) for file in sorted(dex.glob('classes*.dex'))]


def build(variant, tools):
    bt, ndk_bin, target, jdk = tools
    work = ROOT / '.build/android' / variant
    work.mkdir(parents=True, exist_ok=True)
    res = work / 'res/drawable'
    res.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS / 'icons/touch_lab.png', res / 'touch_lab.png')
    library = work / 'libtouchlab.so'
    native = ROOT / 'native/input'
    sources = [native / 'touch_input.cpp', native / 'android_bridge.cpp']
    flags = ['-O2', '-DNDEBUG']
    if variant == 'debug':
        sources.append(ROOT / 'tests/touch_input_test.cpp')
        flags = ['-Og', '-g', '-DTOUCHLAB_SELF_TEST', f'-I{native}']
    run(ndk_bin / 'clang++.exe', f'--target=aarch64-linux-android{MIN_API}', '-std=c++20', '-shared', '-fPIC',
        '-static-libstdc++', '-fvisibility=hidden', '-Wall', '-Wextra', '-Wl,-z,max-page-size=16384',
        *flags, *sources, '-o', library)
    elf = elf_alignment(ndk_bin / 'llvm-readelf.exe', library)
    java = jdk / 'java.exe'
    dex = compile_dex(work, bt, target, jdk)
    compiled, raw, aligned = work / 'resources.zip', work / 'raw.apk', work / 'aligned.apk'
    run(bt / 'aapt2.exe', 'compile', '--dir', res.parent, '-o', compiled)
    debug_flags = ['--debug-mode'] if variant == 'debug' else []
    run(bt / 'aapt2.exe', 'link', '-I', target, '--manifest', ANDROID / 'AndroidManifest.xml',
        *debug_flags, '-o', raw, compiled)
    library_name = 'lib/arm64-v8a/libtouchlab.so'
    runtime_files = [ASSETS / 'controls/controls_manifest.json', *sorted((ASSETS / 'controls/layouts').glob('*.json')),
                     *sorted((ASSETS / 'controls/themes').glob('*.json')),
                     *sorted((ASSETS / 'controls/png/256').glob('*.png'))]
    with zipfile.ZipFile(raw, 'a') as archive:
        for name, contents in dex:
            append_blob(archive, name, contents, zipfile.ZIP_DEFLATED)
        for file in runtime_files:
            append_blob(archive, 'assets/' + file.relative_to(ASSETS).as_posix(), file.read_bytes(), zipfile.ZIP_DEFLATED)
        append_blob(archive, library_name, library.read_bytes(), zipfile.ZIP_STORED)
    zipalign = bt / 'zipalign.exe'
    run(zipalign, '-f', '-P', '16', '4', raw, aligned)
    if variant == 'debug':
        keystore = work.parent / 'debug.keystore'
        if not keystore.exists():
            run(jdk / 'keytool.exe', '-genkeypair', '-storetype', 'PKCS12', '-keystore', keystore,
                '-storepass', 'android', '-keypass', 'android', '-alias', 'androiddebugkey',
                '-keyalg', 'RSA', '-keysize', '2048', '-validity', '10000', '-dname', 'CN=Android Debug,O=Android,C=US')
        output = DIST / 'Touch-Lab-arm64-debug.apk'
        signer = [java, '--enable-native-access=ALL-UNNAMED', '-jar', bt / 'lib/apksigner.jar']
        run(*signer, 'sign', '--ks', keystore, '--ks-pass', 'pass:android', '--v4-signing-enabled', 'false',
            '--out', output, aligned)
        run(*signer, 'verify', '--verbose', output)
    else:
        output = DIST / 'Touch-Lab-arm64-release-unsigned.apk'
        shutil.copyfile(aligned, output)
    offset = same_alignment(output, zipalign, library_name)
    with zipfile.ZipFile(output) as archive:
        for file in runtime_files:
            asset_name = 'assets/' + file.relative_to(ASSETS).as_posix()
            if archive.read(asset_name) != file.read_bytes():
                raise ValueError(f'APK asset differs from its source: {asset_name}')
    print(f'{output.name}: ELF alignment {min(elf)}, APK native offset {offset}')
    return dict(file=output.name, bytes=output.stat().st_size,
                sha256=hashlib.sha256(output.read_bytes()).hexdigest(), elf_load_alignments=elf,
                native_zip_offset=offset, signed=variant == 'debug')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant', choices=('both', 'debug', 'release'), default='both')
    args = parser.parse_args()
    DIST.mkdir(exist_ok=True)
    tools = locate()
    variants = ['debug', 'release'] if args.variant == 'both' else [args.variant]
    manifest = ET.parse(ANDROID / 'AndroidManifest.xml').getroot()
    version = manifest.attrib['{http://schemas.android.com/apk/res/android}versionName']
    report = dict(app='Touch Lab', version=version, package=manifest.attrib['package'], abi='arm64-v8a', min_api=MIN_API,
                  target_api=TARGET_API, ndk=NDK, build_tools=BUILD_TOOLS, page_alignment=PAGE_SIZE,
                  packages={variant: build(variant, tools) for variant in variants})
    (DIST / 'build-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    sums = [f'{entry["sha256"]}  {entry["file"]}' for entry in report['packages'].values()]
    (DIST / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='ascii')


if __name__ == '__main__':
    main()
