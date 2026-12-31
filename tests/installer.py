"""Exercise the English menu and local installation without host changes."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

build = Path(sys.argv[1]).resolve()
installer = build / 'install-ros4d'
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    env = {'HOME': tmp, 'PATH': '/nonexistent'}
    cancel = home / 'cancel.deb'
    result = sp.check_output([installer, '--install', '-o', cancel],
                             input='bad\n1\n1\n1\nn\n', text=True)
    assert 'Cancelled' in result and not cancel.exists()
    for dds in ('cyclone', 'fast', 'both'):
        for launch in ('none', 'host', 'bundled'):
            target = home / f'{dds}-{launch}.deb'
            if dds == 'both' and launch == 'bundled':
                sp.run([installer, '-o', target], input='3\n3\n2\ny\n', text=True, check=True)
            else:
                sp.run([installer, '--dds', dds, '--launch', launch, '--examples', '-o', target],
                       check=True)
            root = home / target.stem
            db = root / 'var/lib/dpkg'
            db.mkdir(parents=True)
            (db / 'status').touch()
            if launch == 'host':
                # The test database does not contain the host Python package.
                assert sp.check_output(['dpkg-deb', '-f', target, 'Depends']).strip() == b'python3.12'
                sp.run(['dpkg-deb', '-x', target, root], check=True)
            else:
                sp.run(['dpkg', f'--root={root}', '--force-not-root', f'--log={root}/dpkg.log',
                        '-i', target], check=True)
            base = root / 'usr/lib/ros4d'
            cli = root / 'usr/bin/ros4d'
            assert (base / 'launch').exists() == (launch != 'none')
            assert (base / 'launch/bin/python3.12').exists() == (launch == 'bundled')
            for kind in ('cyclone', 'fast'):
                enabled = dds in (kind, 'both')
                assert (base / kind).exists() == enabled
                if enabled:
                    cmd = ['run', 'ros4d_examples', 'probe'] if launch == 'none' else [
                        'launch', 'ros4d_examples', 'demo.launch.py']
                    output = sp.check_output([cli, *cmd, '--rmw', kind, '--domain', '79'],
                                             env=env, timeout=15, stderr=sp.STDOUT)
                    assert b'PASS start=' in output and b'[ERROR]' not in output, output
    plain = home / 'plain.deb'
    sp.run([installer, '--dds', 'cyclone', '-o', plain], check=True)
    files = sp.check_output(['dpkg-deb', '-c', plain], text=True)
    assert '/app/probe' not in files and '/fast/' not in files and '/launch/' not in files
    assert sp.run([installer, '--dds', 'fast', '-o', plain]).returncode != 0
    print('Installer checks passed')
