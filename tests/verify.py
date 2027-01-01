"""Build, test and repackage locally. No upload or system installation."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess as sp
import tomllib

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / 'Cargo.toml').read_text())['package']['version']


def run(*args, cwd=ROOT):
    print('+', *args, flush=True)
    sp.run(args, cwd=cwd, check=True)


def hashes(out):
    result = {}
    for path in sorted(out.glob('*.deb')):
        with path.open('rb') as stream:
            result[path.name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    if not result:
        raise RuntimeError(f'No DEBs in {out}')
    return result


def build(out, profile):
    run('cmake', '-S', ROOT, '-B', out, f'-DROS4D_PROFILE={profile}',
        '-DROS4D_EXAMPLES=' + ('ON' if profile == 'standard' else 'OFF'))
    run('cmake', '--build', out, '--parallel', '3')
    run('ctest', '--test-dir', out, '--output-on-failure')
    run('cpack', '-G', 'DEB', cwd=out)
    first = hashes(out)
    run('cpack', '-G', 'DEB', cwd=out)
    if first != hashes(out):
        raise RuntimeError(f'Non-repeatable DEB build in {out}')
    print('Repeat packaging SHA-256 OK', first, flush=True)


def verify(out, matrix, previous):
    # Match release directory permissions regardless of the caller’s umask.
    os.umask(0o022)
    out.mkdir(parents=True, exist_ok=False)
    # Keep timestamps stable across both CPack passes in this invocation.
    os.environ.setdefault('SOURCE_DATE_EPOCH', str(int((ROOT / 'Cargo.toml').stat().st_mtime)))
    run('cargo', 'fmt', '--check')
    run('cargo', 'clippy', '--all-targets', '--locked', '--', '-D', 'warnings')
    for directory in ('tests', 'cmake/packaging'):
        for script in sorted((ROOT / directory).rglob('*.sh')):
            run('bash', '-n', script)
    build(out, 'standard')
    run('/usr/bin/python3', 'cmake/packaging/inventory.py', out, out / 'inventory')
    run('/usr/bin/python3', 'tests/notices.py', out / 'inventory')
    run('/usr/bin/python3', 'tests/deb.py', out, VERSION)
    options = []
    if matrix:
        for profile in ('lean', 'minimal'):
            build(out / profile, profile)
        options.extend(['--variants', out])
    if previous:
        options.extend(['--previous', previous.resolve()])
    run('/usr/bin/python3', 'tests/upgrade.py', out, *options)
    run('/usr/bin/python3', 'tests/benchmarks/measure.py', out / 'portable')
    print('Local checks passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new CMake build directory')
    parser.add_argument('--matrix', action='store_true', help='also test lean and minimal')
    parser.add_argument('--previous', type=Path, help='trusted older runtime DEB for upgrade test')
    args = parser.parse_args()
    verify(args.output.resolve(), args.matrix, args.previous)
