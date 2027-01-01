"""Flag missing package notices and unexpected files for manual release review."""
from collections import Counter
import csv
import hashlib
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
inventory = Path(sys.argv[1])
sources = [root / 'LICENSE', *root.glob('src/launch/*.py'),
           *root.glob('examples/ros4d_examples/*.launch.*')]
known = {(p.name, hashlib.sha256(p.read_bytes()).hexdigest()) for p in sources if p.is_file()}
counts = Counter()
problems = set()
with (inventory / 'files.csv').open(newline='') as stream:
    for row in csv.DictReader(stream):
        name, package, digest = row['path'], row['package'], row['sha256']
        if package:
            notice = inventory / 'copyright' / package
            if not notice.is_file() or not notice.stat().st_size:
                problems.add(f'Missing notice for {package}')
            counts['Debian'] += 1
        elif (Path(name).name, digest) in known:
            counts['source match'] += 1
        elif '/share/ament_index/resource_index/packages/' in name and digest == hashlib.sha256(b'').hexdigest():
            counts['empty marker'] += 1
        elif name in ('run', 'dds-domain', 'app/bench', 'app/probe', 'runtime.list') or re.fullmatch(
                r'(ros|fast)/libros4d_examples__rosidl_[a-z_]+\.so', name):
            counts['expected build output'] += 1
            print('Review generated file:', name)
        else:
            problems.add(f'Unclassified: {name}')
print(dict(counts))
if not counts['Debian']:
    problems.add('No Debian records')
if problems:
    sys.exit('\n'.join(sorted(problems)))
