"""Validate both package boundaries and the combined development tree."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

out = Path(sys.argv[1]).resolve()
profile = sys.argv[2]
examples = sys.argv[3] == 'ON'
runtime = out / 'runtime'
bundle = out / 'portable'


def files(root):
    return {p.relative_to(root) for p in root.rglob('*') if p.is_symlink() or p.is_file()}


base = files(runtime)
extra = files(out / 'examples')
assert not (base & extra), base & extra
assert bool(extra) == examples
assert files(bundle) == base | extra
assert not (bundle / 'run').samefile(runtime / 'run')
for file in files(bundle):
    (bundle / file).resolve(strict=True).relative_to(bundle.resolve())
    assert file.suffix != '.sh'
assert 'probe' not in os.listdir(runtime / 'app')
assert (runtime / 'app/bench').exists() == (profile == 'minimal')
assert (runtime / 'launch/bin/python3.12').exists() == (profile == 'standard')
assert (runtime / 'launch').exists() == (profile != 'minimal')
assert not (bundle / 'ross').exists()
with tempfile.TemporaryDirectory() as home:
    env = {'PATH': '/nonexistent', 'HOME': home}
    for name in ('ros4d', 'fallback/ros2'):
        subprocess.run([runtime / name, '--help'], env=env, check=True)
    if profile != 'minimal':
        for kind in ('cyclone', 'fast'):
            for app in (runtime / 'app').iterdir():
                paths = ':'.join(str(runtime / d) for d in (kind, 'ros', 'system'))
                deps = subprocess.check_output([runtime / 'system/ld-linux-x86-64.so.2',
                    '--inhibit-cache', '--library-path', paths, '--list', app], text=True, env=env)
                for line in deps.splitlines():
                    if ' => /' in line:
                        dep = Path(line.split(' => ')[1].split(' (')[0])
                        assert dep.is_relative_to(runtime), (app, dep)
