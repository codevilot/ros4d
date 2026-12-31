"""Measure the same installed example for each DDS and Launch combination."""
import argparse
from pathlib import Path
import subprocess as sp
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('build', type=Path)
parser.add_argument('--scratch', action='store_true', help='also run each bundle in local Docker')
args = parser.parse_args()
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
            print(kind, 'launch' if launch else 'run-only', size, 'bytes', flush=True)
            if args.scratch:
                sp.run([sys.executable, Path(__file__).with_name('scratch.py'), out], check=True)
