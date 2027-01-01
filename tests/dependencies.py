"""Check every ELF DT_NEEDED entry in each isolated loader search path."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group(required=True)
mode.add_argument('build', nargs='?', type=Path, help='CMake build directory')
mode.add_argument('--doctor', type=Path, help='standalone bundle to inspect without running nodes')
args = parser.parse_args()
if not shutil.which('readelf', path='/usr/bin:/bin'):
    sys.exit('Install binutils on the inspection host (readelf required)')
backends = {'cyclone': 'librmw_cyclonedds_cpp.so', 'fast': 'librmw_fastrtps_cpp.so'}
if args.doctor:
    roots = [args.doctor.resolve()]
else:
    out = args.build.resolve()
    roots = [out / 'runtime', out / 'portable']


def needed(path):
    with path.open('rb') as stream:
        if stream.read(4) != b'\x7fELF':
            return None
    text = subprocess.check_output(['readelf', '-dW', path],
                                   env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'}, text=True)
    return re.findall(r'\(NEEDED\).*?\[(.*?)\]', text)


errors = []
for root in roots:
    kinds = [k for k in backends if (root / k).is_dir()] if args.doctor else list(backends)
    if not kinds:
        sys.exit(f'{root}: no standalone DDS backend found. For shared apps use ros4d --bundle DIR check')
    for name in ('ros4d', 'system/ld-linux-x86-64.so.2'):
        if not (root / name).is_file() or not os.access(root / name, os.X_OK):
            errors.append(f'Missing or non-executable: {root / name}')
    for kind in kinds:
        plugin = root / kind / backends[kind]
        if not plugin.is_file() or needed(plugin) is None:
            errors.append(f'Missing or invalid DDS plugin: {plugin}')
    if args.doctor:
        print(root, 'Launch:', 'present' if (root / 'launch').is_dir() else 'absent')
        manifest = root / 'runtime.list'
        if manifest.is_file():
            for name in manifest.read_text().splitlines():
                if not (root / name).is_file():
                    errors.append(f'Missing runtime file: {name}')
    files = {p: deps for p in root.rglob('*') if p.is_file() and not p.is_symlink()
             and (deps := needed(p)) is not None}
    for kind in kinds:
        checked = 0
        for path, deps in files.items():
            group = path.relative_to(root).parts[0]
            if group in ('fast', 'cyclone') and group != kind:
                continue
            search = [kind, 'ros', 'system']
            if group == 'launch':
                search.insert(0, 'launch/lib')
            if group == 'dds-domain':
                search = ['system']
            for dep in deps:
                if '/' in dep or not any((root / folder / dep).is_file() for folder in search):
                    errors.append(f'{kind} {path.relative_to(root)} needs {dep}')
            checked += 1
        print(root.name, kind, checked, 'ELF files')
if errors:
    sys.exit('\n'.join(errors))
