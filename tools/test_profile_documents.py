"""Run the Android profile document codec on the desktop JDK."""

import hashlib
import os
import tempfile
from urllib.request import urlopen

from build_android import ANDROID, ROOT, java_bin, run


JAR_NAME = 'json-20250517.jar'
JAR_URL = f'https://repo.maven.apache.org/maven2/org/json/json/20250517/{JAR_NAME}'
SHA256 = '3ea61b2a06e31edf1c91134fe9106b0ebb16628be169f3db75bc7a2b06b45796'


def main():
    work = ROOT / '.build'
    work.mkdir(exist_ok=True)
    jar = work / JAR_NAME
    if not jar.is_file():
        with urlopen(JAR_URL, timeout=15) as response:
            data = response.read(256 * 1024)
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise ValueError('JSON-java dependency has an unexpected digest')
        jar.write_bytes(data)
    if hashlib.sha256(jar.read_bytes()).hexdigest() != SHA256:
        raise ValueError('Cached JSON-java dependency has an unexpected digest')
    suffix = '.exe' if os.name == 'nt' else ''
    jdk = java_bin()
    source = ANDROID / 'src/org/touchlab/evolved'
    with tempfile.TemporaryDirectory(prefix='profile-tests-', dir=work) as classes:
        run(jdk / f'javac{suffix}', '--release', '8', '-Xlint:-options', '-encoding', 'UTF-8',
            '-classpath', jar, '-d', classes, source / 'ControlAdjustment.java', source / 'ProfileDocument.java',
            source / 'LayoutBounds.java',
            ROOT / 'tests/ProfileDocumentTest.java')
        run(jdk / f'java{suffix}', '-classpath', os.pathsep.join((classes, str(jar))),
            'org.touchlab.evolved.ProfileDocumentTest', ROOT / 'assets/controls/layouts')


if __name__ == '__main__':
    main()
