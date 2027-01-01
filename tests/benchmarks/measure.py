"""Benchmark the actual CMake bundle locally or in disposable Docker containers."""
import argparse
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time


def run_pair(rx, tx, env=None):
    with sp.Popen(rx, env=env, stdout=sp.PIPE, text=True) as proc:
        try:
            time.sleep(0.6)
            sp.run(tx, env=env, timeout=15, check=True)
            output, _ = proc.communicate(timeout=15)
            print(output, end='')
            if proc.returncode or 'rx 100 ' not in output:
                raise RuntimeError('receiver did not get all 100 samples')
        finally:
            if proc.poll() is None:
                proc.kill()


def measure(bundle, kind, payload, image):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        dest = root / 'bundle'
        (dest / 'app').mkdir(parents=True)
        shutil.copy2(bundle / 'app/bench', dest / 'app')
        shutil.copy2(bundle / 'run', dest)
        for part in ('ros', 'system', kind):
            shutil.copytree(bundle / part, dest / part, symlinks=True,
                            ignore=shutil.ignore_patterns('lib') if part == 'ros' else None)
        print(kind, 'bytes', sp.check_output(['du', '-sb', dest], text=True).split()[0], flush=True)
        if image == 'host':
            cmd = [dest / 'run', kind]
            run_pair(cmd, [*cmd, payload], {'HOME': temp, 'PATH': '/nonexistent'})
            return
        (root / 'tmp').mkdir(mode=0o777)
        (root / 'tmp').chmod(0o1777)
        (root / 'Dockerfile').write_text(
            f'FROM {image}\nCOPY bundle /bundle\nCOPY tmp /tmp\nENV HOME=/tmp\n'
            f'ENTRYPOINT ["/bundle/run","{kind}"]\n')
        tag = f'ros4d-bench:{kind}-{image.split(":")[0]}'
        sp.run(['docker', 'build', '-q', '-t', tag, root], check=True)
        sp.run(['docker', 'image', 'inspect', '-f', '{{.Size}}', tag], check=True)
        cid = sp.check_output(['docker', 'create', '--network', 'none', tag], text=True).strip()
        try:
            run_pair(['docker', 'start', '-a', cid],
                     ['docker', 'exec', cid, '/bundle/run', kind, payload])
        finally:
            sp.run(['docker', 'rm', '-f', cid], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--payload', type=int, default=64)
    parser.add_argument('--image', choices=['host', 'scratch', 'ubuntu:24.04', 'alpine:3.21'], default='host')
    args = parser.parse_args()
    if args.payload < 8:
        parser.error('Payload must include an 8-byte timestamp')
    for middleware in ('cyclone', 'fast'):
        measure(args.bundle.resolve(), middleware, str(args.payload), args.image)
