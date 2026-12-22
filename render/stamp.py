"""gives every style, script and media address a version taken from the file's contents

browsers keep files for about ten minutes, so after an update a returning visitor could get
the new page with the old styles, which looks broken. a new address makes them fetch the new file

run it after changing any of these files: python render/stamp.py
with --check it changes nothing and fails if a version is out of date
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# a file comes after the files it mentions, because stamping a file changes its own contents
FILES = [
    'compiler/worker.js',
    'compiler/try.js',
    'index.html',
    'resume.html',
    'privacy/index.html',
    'sms/index.html',
    'terms/index.html',
]

# a quoted local address, with or without a version already on it
ADDRESS = re.compile(r'''(["'])(/?[\w./-]+\.(?:css|js|zip|webp|jpg|png|mp4))(?:\?v=\w+)?\1''')


def version(path):
    # git may change line endings between computers, so they are left out of the version
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()[:8]


def stamp(text, folder):
    def add_version(match):
        quote, address = match.groups()
        # an address is relative to the page, except in try.js, where it is relative to the home page
        places = [ROOT / address.lstrip('/')] if address.startswith('/') else [folder / address, ROOT / address]
        for place in places:
            if place.is_file():
                return f'{quote}{address}?v={version(place)}{quote}'
        return match.group(0)
    return ADDRESS.sub(add_version, text)


def main():
    check = '--check' in sys.argv
    stale = []
    for name in FILES:
        path = ROOT / name
        before = path.read_bytes().decode('utf-8')
        after = stamp(before, path.parent)
        if after != before:
            stale.append(name)
            if not check:
                path.write_bytes(after.encode('utf-8'))
    if check and stale:
        sys.exit('out of date versions in ' + ', '.join(stale) + '\nrun: python render/stamp.py')
    print('updated ' + ', '.join(stale) if stale else 'every version is up to date')


if __name__ == '__main__':
    main()
