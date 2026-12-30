"""Check every ELF DT_NEEDED entry in each isolated loader search path."""
from pathlib import Path
import re
import subprocess
import sys

out = Path(sys.argv[1]).resolve()


def needed(path):
    with path.open('rb') as stream:
        if stream.read(4) != b'\x7fELF':
            return None
    text = subprocess.check_output(['readelf', '-dW', path],
                                   env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'}, text=True)
    return re.findall(r'\(NEEDED\).*?\[(.*?)\]', text)


errors = []
for root in (out / 'runtime', out / 'portable'):
    files = {p: deps for p in root.rglob('*') if p.is_file() and not p.is_symlink()
             and (deps := needed(p)) is not None}
    for kind in ('cyclone', 'fast'):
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
                    errors.append(f'{kind} {path.relative_to(out)} needs {dep}')
            checked += 1
        print(root.name, kind, checked, 'ELF files')
if errors:
    sys.exit('\n'.join(errors))
