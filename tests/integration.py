"""Integration checks run against a built bundle, isolated from host ROS settings."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
import unittest

BUNDLE = Path(sys.argv.pop(1)).resolve()
KINDS = os.getenv('TEST_RMWS', 'cyclone fast').split()


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(HOME=tmp.name, XDG_CONFIG_HOME=tmp.name, PATH='/usr/bin:/bin')

    def call(self, *args, expected=0, timeout=12):
        proc = sp.run([BUNDLE / 'ros4d', *args], env=self.env, stdout=sp.PIPE,
                      stderr=sp.STDOUT, text=True, timeout=timeout)
        self.assertEqual(proc.returncode, expected, proc.stdout)
        return proc.stdout

    @contextmanager
    def node(self, *args):
        with tempfile.TemporaryFile() as log:
            proc = sp.Popen([BUNDLE / 'ros4d', 'run', *args], env=self.env,
                            stdout=log, stderr=sp.STDOUT)
            try:
                time.sleep(0.65)
                if proc.poll() is not None:
                    log.seek(0)
                    self.fail(log.read().decode())
                maps = Path(f'/proc/{proc.pid}/maps').read_text()
                self.assertNotIn('/opt/ros/', maps)
                yield
                self.assertIsNone(proc.poll())
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            log.seek(0)
            self.assertNotRegex(log.read().decode(), 'ERROR|FATAL')

    def running_output(self, *args, seconds=4):
        with self.assertRaises(sp.TimeoutExpired) as error:
            self.call('run', *args, timeout=seconds)
        return (error.exception.output or b'').decode()

    def service(self, *args):
        output = self.call('run', 'add_two_ints_client', *args)
        self.assertIn('Result of add_two_ints: 5', output)

    def isolated(self, *args):
        output = self.running_output('add_two_ints_client', *args)
        self.assertIn('service not available', output)
        self.assertNotIn('Result of add_two_ints', output)

    def test_context(self):
        for kind in KINDS:
            self.call('context', 'add', kind, '--domain', '86', '--rmw', kind)
            self.call('use', kind)
            self.assertIn(kind, self.call('context', 'list'))
            with self.node('add_two_ints_server'):
                self.service()
                self.isolated('--domain', '87')

    def test_dds_config(self):
        file = self.home / 'robot a.xml'
        xml = Path('examples/configs/robot-a.xml').read_text()
        file.write_text(xml)
        self.call('context', 'add', 'file', '--dds-config', file)
        self.call('context', 'add', 'inline', '--dds-xml', xml)
        self.call('context', 'add', 'tagged', '--tag', 'robot-a', '--domain', '86')
        self.assertIn('domain=86', self.call('use', 'file'))
        with self.node('add_two_ints_server'):
            self.service('--context', 'inline')
            self.service('--context', 'tagged')
            self.service('--tag', 'robot-a')
            self.isolated('--tag', 'robot-b')
        file.write_text(xml.replace('Id="86"', 'Id="87"'))
        self.assertIn('domain=87', self.call('use', 'file'))
        self.call('run', 'probe', '--domain', '86', expected=2)
        self.call('run', 'probe', '--dds-xml', '<CycloneDDS>', expected=2)
        self.assertIn('PASS start', self.call('launch', 'ros4d_examples',
                      'demo.launch.py', '--context', 'inline'))
        plan = self.home / 'old.ross'
        self.call('freeze', plan, 'examples/ros4d_examples/demo.launch.py')
        self.assertIn('PASS start', self.call('launch', plan, '--context', 'file'))
        self.assertIn('PASS start', self.call('run', 'probe', '--no-dds-config', '--rmw', 'fast'))

    def test_examples(self):
        for kind in KINDS:
            args = ['--rmw', kind]
            with self.node('add_two_ints_server', *args):
                self.service(*args)
            with self.node('fibonacci_action_server', *args):
                result = self.call('run', 'fibonacci_action_client', *args, timeout=20)
                self.assertIn('Next number', result)
                self.assertRegex(result, 'Result received: .*55')

    def test_runtime(self):
        for kind in KINDS:
            args = ['--rmw', kind, '--domain', '89']
            for app in ('component_container', 'component_container_mt', 'lifecycle_talker'):
                with self.node(app, *args):
                    time.sleep(0.35)
            with self.node('static_transform_publisher', *args, '--', '--x', '1',
                           '--frame-id', 'base', '--child-frame-id', 'camera'):
                data = self.running_output('tf2_echo', *args, '--', 'base', 'camera', seconds=6)
                self.assertIn('Translation: [1.000, 0.000, 0.000]', data)

    def test_launch(self):
        for kind in KINDS:
            args = ['--rmw', kind, '--domain', '86']
            for start, cmd in (
                (41, ['run', 'probe', *args, '--', '--ros-args', '-p', 'start:=41']),
                (50, ['launch', 'ros4d_examples', 'demo.launch.py', 'start:=50', *args]),
                (51, ['launch', 'examples/ros4d_examples/demo.launch.xml', *args]),
                (52, ['launch', 'ros4d_examples', 'demo.launch.yaml', *args]),
            ):
                self.assertIn(f'PASS start={start} Reading={start+1} workers=2', self.call(*cmd))
        for n in (81, 82):
            self.env['ROSS_READING'] = str(n)
            output = self.call('launch', 'ros4d_examples', 'dynamic.launch.py', '--domain', '86')
            self.assertIn(f'PASS start={n} Reading={n+1} workers=2', output)


if __name__ == '__main__':
    unittest.main()
