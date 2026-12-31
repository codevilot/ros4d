"""Exercise local DEB ownership changes in a private, unprivileged dpkg database."""
import argparse
from pathlib import Path
import subprocess as sp
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / 'Cargo.toml').read_text())['package']['version']


def field(deb, key):
    return sp.check_output(['dpkg-deb', '-f', deb, key], text=True).strip()


def verify(out, previous=None, variants=None):
    runtime = out / f'ros4d_{VERSION}_amd64.deb'
    examples = out / f'ros4d-examples_{VERSION}_amd64.deb'
    assert not field(examples, 'Replaces')
    assert not field(examples, 'Breaks')
    assert field(examples, 'Depends') == f'ros4d (= {VERSION}) | ros4d-lean (= {VERSION})'
    if previous:
        assert field(previous, 'Package') == 'ros4d'
        sp.run(['dpkg', '--compare-versions', field(previous, 'Version'), 'lt', VERSION], check=True)

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        db = root / 'var/lib/dpkg'
        db.mkdir(parents=True)
        (db / 'status').touch()
        cli = root / 'usr/bin/ros4d'
        app = root / 'usr/lib/ros4d/app'
        env = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'HOME': directory, 'LC_ALL': 'C'}

        def dpkg(*args, conflict=False):
            result = sp.run(['dpkg', f'--root={root}', '--force-not-root',
                             f'--log={root}/dpkg.log', '--auto-deconfigure', *args],
                            env=env, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=60)
            if conflict:
                assert result.returncode and 'conflicts with' in result.stdout, result.stdout
            elif result.returncode:
                raise RuntimeError(result.stdout)

        if previous:
            dpkg('-i', previous)
            assert cli.is_symlink()
        dpkg('-i', examples, runtime)
        assert (app / 'probe').is_file()
        assert sp.check_output([cli, '--version'], env=env, text=True).strip() == f'ros4d {VERSION}'
        dpkg('--remove', 'ros4d-examples')
        assert not (app / 'probe').exists()
        assert (app / 'tf2_echo').is_file()
        dpkg('-i', runtime, examples)
        assert (app / 'probe').is_file()
        dpkg('--remove', 'ros4d-examples')
        if variants:
            for name in ('lean', 'minimal'):
                other = variants / name / f'ros4d-{name}_{VERSION}_amd64.deb'
                assert field(other, 'Package') == f'ros4d-{name}'
                dpkg('--unpack', other, conflict=True)
                assert cli.exists() and (app / 'tf2_echo').is_file()
            dpkg('--remove', 'ros4d')
            dpkg('-i', variants / 'minimal' / f'ros4d-minimal_{VERSION}_amd64.deb')
            assert (app / 'bench').is_file() and not (app / 'tf2_echo').exists()
            dpkg('--purge', 'ros4d-minimal')
        else:
            dpkg('--purge', 'ros4d')
        assert not cli.is_symlink()
        print('Package installation, ownership, reinstall and removal passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--previous', type=Path, help='trusted older runtime package')
    parser.add_argument('--variants', type=Path, help='directory containing lean and minimal builds')
    args = parser.parse_args()
    verify(args.out, args.previous, args.variants)
