"""Package trusted Jazzy C++ install trees without executing their binaries."""
import argparse
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import sys
import tempfile

INDEX = Path('share/ament_index/resource_index/packages')


def copy(src, dest):
    if dest.exists() or dest.is_symlink():
        raise ValueError(f'Conflicting file: {dest}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    dest.chmod(0o755 if os.access(src, os.X_OK) else 0o644)


def validate(src):
    with src.open('rb') as stream:
        header = stream.read(20)
    if header[:6] != b'\x7fELF\x02\x01' or header[18:] != b'\x3e\x00':
        raise ValueError(f'Expected x86-64 ELF: {src}')


def overlay(prefix, root, dds):
    apps = []
    for marker in sorted((prefix / INDEX).iterdir()):
        pkg = marker.name
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', pkg):
            raise ValueError(f'Invalid package name: {pkg}')
        for resource in sorted((prefix / INDEX.parent).glob('*/' + pkg)):
            if resource.is_file():
                copy(resource, root / 'ros' / resource.relative_to(prefix))
        share = prefix / 'share' / pkg
        for item in sorted(share.rglob('*')):
            if item.is_symlink() and item.is_dir():
                raise ValueError(f'Unsupported directory link: {item}')
            part = item.relative_to(share).parts[0]
            if part in ('cmake', 'hook', 'environment', 'rust') or part.startswith('local_setup.'):
                continue
            if part.startswith('package.') and part != 'package.xml':
                continue
            if item.is_file():
                copy(item, root / 'ros' / item.relative_to(prefix))
        for exe in sorted((prefix / 'lib' / pkg).glob('*')):
            if not exe.is_file() or not os.access(exe, os.X_OK):
                continue
            name = exe.name
            if name == 'launch' or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', name):
                raise ValueError(f'Unsupported executable name: {name}')
            validate(exe)
            copy(exe, root / 'app' / name)
            link = root / 'ros/lib' / pkg / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to('../../../app/' + name)
            apps.append((pkg, name))
    for lib in sorted((prefix / 'lib').glob('*.so*')):
        if not lib.is_file() or lib.name.endswith('__rosidl_generator_py.so'):
            continue
        if dds == 'cyclone' and '__rosidl_typesupport_fastrtps_' in lib.name:
            continue
        validate(lib)
        if any((root / folder / lib.name).exists() for folder in (dds, 'system')):
            raise ValueError(f'Runtime library conflict: {lib.name}')
        copy(lib, root / 'ros' / lib.name)
    return apps


def pack(base, args):
    if args.require_lib and not args.shared:
        raise ValueError('--require-lib requires --shared')
    for name in args.require_lib:
        if not re.fullmatch(r'lib[A-Za-z0-9_.+-]+[.]so(?:[.][0-9]+)*', name):
            raise ValueError(f'Expected a library filename, got {name!r}')
    source = args.install.resolve(strict=True)
    out = args.output.absolute()
    if out.exists() or out.is_symlink():
        raise ValueError(f'Output already exists: {out}')
    if out.resolve().is_relative_to(source):
        raise ValueError('Choose an output outside the install tree')
    manifest = base / 'runtime.list'
    if not manifest.is_file():
        raise ValueError('Packing requires a standard or lean build with runtime.list')
    prefixes = [source] if (source / INDEX).is_dir() else [
        p for p in sorted(source.iterdir()) if (p / INDEX).is_dir()]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp) / 'bundle'
        runtime_files = set()
        for entry in manifest.read_text().splitlines():
            path = Path(entry)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Invalid runtime manifest')
            if path.parts[0] in ('fast', 'cyclone') and path.parts[0] != args.dds:
                continue
            if args.no_launch and path.parts[0] == 'launch':
                continue
            runtime_files.add(path)
            if args.shared:
                continue
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(base / path, dest, follow_symlinks=False)
        apps = [app for prefix in prefixes for app in overlay(prefix, root, args.dds)]
        if not apps:
            raise ValueError('No C++ executables found under lib/<package>')
        if args.shared:
            for lib in (root / 'ros').glob('*.so*'):
                if any(Path(folder, lib.name) in runtime_files for folder in (args.dds, 'ros', 'system')):
                    raise ValueError(f'Runtime library conflict: {lib.name}')
            mode = 'run' if args.no_launch else 'launch'
            meta = [sys.argv[2], args.dds, mode, *sorted(set(args.require_lib))]
            (root / 'ros4d.shared').write_text(' '.join(meta) + '\n')
        for dispatch in (root / 'ros').glob('lib*__rosidl_typesupport_cpp.so'):
            stem = dispatch.name.removesuffix('cpp.so')
            backend = 'fastrtps_cpp.so' if args.dds == 'fast' else 'introspection_cpp.so'
            if not any((root / d / (stem + backend)).is_file() for d in ('ros', args.dds)):
                raise ValueError(f'Missing C++ type support: {stem + backend}')
        for file in sorted(root.rglob('*')):
            if file.is_symlink():
                file.resolve(strict=True).relative_to(root.resolve())
        external = set(args.require_lib)
        for file in list((root / 'app').iterdir()) + list((root / 'ros').glob('*.so*')):
            info = subprocess.check_output(['/usr/bin/readelf', '-dW', file],
                                           env={'LC_ALL': 'C'}, text=True)
            for dep in re.findall(r'\(NEEDED\).*?\[(.*?)\]', info):
                if '/' in dep:
                    raise ValueError(f'{file.name} has a non-portable dependency: {dep}')
                if not any((root / d / dep).is_file() or Path(d, dep) in runtime_files
                           for d in (args.dds, 'ros', 'system')):
                    if args.shared:
                        external.add(dep)
                        continue
                    raise ValueError(f'{file.name} needs missing library {dep}')
        if args.shared:
            if external:
                print('Required from target:', ', '.join(sorted(external)), file=sys.stderr)
        root.rename(out)
        if args.shared:
            print(shlex.join(['ros4d', '--bundle', str(out), 'check']))
    for pkg, name in apps:
        cli = ['ros4d', '--bundle', str(out)] if args.shared else [str(out / 'ros4d')]
        print(shlex.join([*cli, 'run', pkg, name, '--rmw', args.dds]))


parser = argparse.ArgumentParser(prog='ros4d pack', description=__doc__)
parser.add_argument('--require-lib', action='append', default=[], metavar='SONAME',
                    help='require a dynamically loaded plugin in shared mode (repeatable)')
parser.add_argument('--shared', action='store_true', help='store only the application and use the target ROS4D runtime')
parser.add_argument('--no-launch', action='store_true', help='omit Launch and its Python runtime')
parser.add_argument('install', type=Path)
parser.add_argument('--dds', choices=['cyclone', 'fast'], required=True)
parser.add_argument('-o', '--output', type=Path, default=Path('ros4d-bundle'))
try:
    pack(Path(sys.argv[1]), parser.parse_args(sys.argv[3:]))
except (OSError, ValueError, subprocess.CalledProcessError) as error:
    parser.error(str(error))
