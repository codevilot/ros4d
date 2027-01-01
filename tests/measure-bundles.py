"""Measure the same installed example for each DDS and Launch combination."""
import argparse
from pathlib import Path
import subprocess as sp
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('build', type=Path)
parser.add_argument('--scratch', action='store_true', help='also run each bundle in local Docker')
parser.add_argument('--baseline', type=Path, help='previous four-line measurement report, fail on growth')
args = parser.parse_args()
limits = {}
if args.baseline:
    for line in args.baseline.read_text().splitlines():
        backend, mode, count, unit = line.split()
        if unit != 'bytes' or (backend, mode) in limits:
            parser.error(f'Invalid baseline line: {line}')
        limits[backend, mode] = int(count)
    if set(limits) != {(k, m) for k in ('cyclone', 'fast') for m in ('launch', 'run-only')}:
        parser.error('Expected one measurement per DDS and Launch combination')
growth = []
build = args.build.resolve(strict=True)
for kind in ('cyclone', 'fast'):
    for launch in (True, False):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'bundle'
            command = [build / 'portable/ros4d', 'pack', build / 'fixtures',
                       '--dds', kind, '-o', out]
            if not launch:
                command.append('--no-launch')
            sp.run(command, check=True, stdout=sp.DEVNULL)
            size = int(sp.check_output(['du', '-sb', out]).split()[0])
            mode = 'launch' if launch else 'run-only'
            print(kind, mode, size, 'bytes', flush=True)
            if limits and size > limits[kind, mode]:
                growth.append(f'{kind} {mode} grew from {limits[kind, mode]} to {size} bytes')
            if args.scratch:
                sp.run([sys.executable, Path(__file__).with_name('scratch.py'), out], check=True)
if growth:
    sys.exit('\n'.join(growth))
