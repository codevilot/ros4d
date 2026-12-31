"""Optional local test with no base image, host libraries or network access."""
import argparse
from pathlib import Path
import subprocess as sp
import tempfile
import uuid


def docker(*args, **kwargs):
    return sp.check_output(['docker', *args], stderr=sp.STDOUT, **kwargs)


def check(bundle):
    if not any((bundle / k).is_dir() for k in ("cyclone", "fast")):
        raise ValueError("No DDS backend in bundle")
    # Import an empty tar locally. No registry pull or build context upload.
    with tempfile.TemporaryDirectory() as tmp:
        for directory in ('tmp', 'bundle'):
            (Path(tmp) / directory).mkdir()
        (Path(tmp) / 'tmp').chmod(0o1777)
        archive = sp.check_output(['tar', '-C', tmp, '-cf', '-', '.'])
        image = docker('import', '-', input=archive).decode().strip()
    try:
        for kind in (k for k in ('cyclone', 'fast') if (bundle / k).is_dir()):
            for command, expected in [
                (['run', 'ros4d_examples', 'probe'], 'PASS start=40 Reading=41 workers=2'),
                (['launch', 'ros4d_examples', 'demo.launch.py'], 'PASS start=42 Reading=43 workers=2'),
            ]:
                if command[0] == 'launch' and not (bundle / 'launch').is_dir():
                    continue
                name = 'ros4d-check-' + uuid.uuid4().hex
                try:
                    output = docker('run', '--name', name, '--rm', '--pull', 'never',
                                    '--read-only', '--network', 'none', '--tmpfs', '/tmp:mode=1777',
                                    '--user', '1000:1000', '-e', 'HOME=/tmp', '-e', 'PATH=/nonexistent',
                                    '--mount', f'type=bind,src={bundle},dst=/bundle,readonly',
                                    image, '/bundle/ros4d', *command, '--rmw', kind, '--domain', '80',
                                    timeout=40).decode()
                except (sp.TimeoutExpired, sp.CalledProcessError) as error:
                    sp.run(['docker', 'rm', '-f', name], capture_output=True)
                    raise RuntimeError(error.output) from error
                if expected not in output or '[ERROR]' in output:
                    raise RuntimeError(output)
                print(kind, command[0], expected, flush=True)
    finally:
        docker('image', 'rm', image)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    check(args.bundle.resolve(strict=True))
