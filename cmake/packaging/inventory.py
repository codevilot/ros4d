"""Match copied bundle contents to local Debian packages and collect notice files.

This is a local provenance report, not a complete static-link or license audit.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile


def entries(tree):
    for path in sorted(tree.rglob('*')):
        if path.is_symlink() or not path.is_file():
            continue
        name = path.relative_to(tree).as_posix()
        if path.suffix == '.zip':
            with zipfile.ZipFile(path) as archive:
                for member in archive.namelist():
                    yield f'{name}!{member}', archive.read(member)
        else:
            yield name, path.read_bytes()


def candidates(name, prefix):
    lib = prefix / 'lib'
    if name.startswith('launch/lib/python312.zip!'):
        yield Path('/usr/lib/python3.12') / name.split('!', 1)[1]
    elif name.startswith(('launch/launch.zip!', 'launch/python/')):
        path = name.removeprefix('launch/launch.zip!').removeprefix('launch/python/')
        yield lib / 'python3.12/site-packages' / path
        yield Path('/usr/lib/python3/dist-packages') / path
    elif name.startswith('launch/share/launch/'):
        yield prefix / name.removeprefix('launch/')
    elif name.startswith('launch/lib/python3.12/'):
        yield Path('/usr') / name.removeprefix('launch/')
    elif name == 'launch/LICENSE.txt':
        yield Path('/usr/lib/python3.12/LICENSE.txt')
    elif name == 'launch/bin/python3.12':
        yield Path('/usr/bin/python3.12')
    elif name.startswith('app/'):
        yield from sorted(lib.glob('*/' + Path(name).name))
    elif '.so' in name:
        for directory in (lib, lib / 'x86_64-linux-gnu', Path('/usr/lib/x86_64-linux-gnu')):
            yield directory / Path(name).name


def inventory(out, dest, prefix):
    rows = []
    sources = set()
    for part in ('runtime', 'examples'):
        if not (out / part).is_dir():
            raise FileNotFoundError(out / part)
        for name, data in entries(out / part):
            source = next((p for p in candidates(name, prefix)
                           if p.is_file() and p.read_bytes() == data), None)
            if source:
                sources.add(str(source))
            rows.append((part, name, hashlib.sha256(data).hexdigest(), str(source or '')))
    owners = {}
    for listing in sorted(Path('/var/lib/dpkg/info').glob('*.list')):
        for line in listing.read_bytes().decode(errors='replace').splitlines():
            if line in sources:
                owners[line] = listing.stem
    packages = sorted(set(owners.values()))
    if not packages:
        raise RuntimeError('No matching Debian package records')
    info = subprocess.check_output(['dpkg-query', '-W', '-f=${binary:Package} ${Version}\\n',
                                    *packages], text=True)
    versions = dict(line.split() for line in info.splitlines())
    dest.mkdir(parents=True, exist_ok=False)
    with (dest / 'files.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['component', 'path', 'sha256', 'source', 'package', 'version'])
        for row in rows:
            package = owners.get(row[-1], '')
            writer.writerow([*row, package, versions.get(package, '')])
    # Report only packages matched to copied bytes in this build.
    components = [
        {'type': 'library', 'name': package, 'version': versions[package],
         'scope': 'required', 'properties': [{'name': 'ros4d:source', 'value': 'dpkg'}]}
        for package in packages
    ]
    report = {'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1,
              'metadata': {'properties': [{'name': 'ros4d:coverage',
                                           'value': 'Matched Debian packages only. See files.csv for gaps.'}]},
              'components': components}
    (dest / 'debian.cdx.json').write_text(json.dumps(report, indent=2) + '\n')
    notices = dest / 'copyright'
    notices.mkdir()
    for package in packages:
        notice = Path('/usr/share/doc') / package.split(':')[0] / 'copyright'
        if notice.is_file():
            shutil.copyfile(notice, notices / package)
    print(len(rows), 'entries,', len(packages), 'packages,', len(list(notices.iterdir())),
          'copyright files,', sum(row[-1] not in owners for row in rows), 'unmatched entries')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--ros-prefix', type=Path, default=Path('/opt/ros/jazzy'))
    args = parser.parse_args()
    inventory(args.build, args.destination, args.ros_prefix)
