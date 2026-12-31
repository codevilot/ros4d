"""Unpack the two local DEBs without changing the host package database."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

out = Path(sys.argv[1]).resolve()
version = sys.argv[2]
runtime = out / f'ros4d_{version}_amd64.deb'
examples = out / f'ros4d-examples_{version}_amd64.deb'


def unpack(package, root):
    sp.run(['dpkg-deb', '-x', package, root], check=True)


with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    env = {'HOME': temp, 'PATH': '/nonexistent', 'XDG_CONFIG_HOME': temp}
    unpack(runtime, root)
    prefix = root / 'usr/lib/ros4d'
    cli = root / 'usr/bin/ros4d'
    assert not (root / 'usr/bin/ros2').exists()
    assert not (root / 'usr/bin/ross').exists()
    assert (root / 'etc/profile.d/ros4d.sh').is_file()
    assert not (prefix / 'app/probe').exists()
    assert not (prefix / 'app/bench').exists()
    assert not list(prefix.rglob('*example*so*'))
    for kind in ('cyclone', 'fast'):
        # Run real ROS nodes from the runtime-only package in clean environments.
        tx = sp.Popen([cli, 'run', 'tf2_ros', 'static_transform_publisher',
                       '--rmw', kind, '--domain', '92', '--', '--x', '1',
                       '--frame-id', 'ros4d_base', '--child-frame-id', 'ros4d_camera'], env=env)
        try:
            try:
                sp.run([cli, 'run', 'tf2_echo', '--rmw', kind, '--domain', '92',
                        '--', 'ros4d_base', 'ros4d_camera'], env=env, timeout=6,
                       stdout=sp.PIPE, stderr=sp.STDOUT, check=True)
            except sp.TimeoutExpired as exc:
                assert b'Translation: [1.000, 0.000, 0.000]' in (exc.output or b''), exc.output
            else:
                raise AssertionError('TF listener exited early')
            assert tx.poll() is None
            print(kind, 'runtime TF OK')
        finally:
            tx.terminate()
            try:
                tx.wait(timeout=3)
            except sp.TimeoutExpired:
                tx.kill()
                tx.wait()
    depends = sp.check_output(['dpkg-deb', '-f', examples, 'Depends'], text=True)
    assert f'ros4d (= {version})' in depends
    unpack(examples, root)
    for args in ([cli, 'run', 'ros4d_examples', 'probe'],
                 [prefix / 'fallback/ros2', 'launch', 'ros4d_examples', 'demo.launch.py']):
        result = sp.check_output([*args, '--domain', '92'], env=env, timeout=12)
        assert b'PASS start' in result, result
    print('Installed example overlay OK')
