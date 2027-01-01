"""Pack the installed CMake example, then run with no ROS environment."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

build = Path(sys.argv[1]).resolve()
cli = build / 'portable/ros4d'
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    env = {'PATH': '/nonexistent', 'HOME': tmp}
    for kind, other in [('cyclone', 'fast'), ('fast', 'cyclone')]:
        source = home / 'install'
        prefix = source / 'ros4d_examples' if kind == 'fast' else source
        shutil.copytree(build / 'fixtures', prefix)
        exe = prefix / 'lib/ros4d_examples/probe'
        exe.rename(home / kind)
        exe.symlink_to(home / kind)
        out = home / ('bundle-' + kind)
        cmd = [cli, 'pack', source, '--dds', kind, '-o', out]

        def fail(message):
            p = subprocess.run(cmd, capture_output=True, env=env, text=True)
            assert p.returncode == 2 and message in p.stderr, p.stderr

        lib = prefix / 'lib/libros4d_examples__rosidl_typesupport_cpp.so'
        lib.rename(home / 'missing')
        fail('needs missing library')
        assert not out.exists()
        (home / 'missing').rename(lib)
        subprocess.run(cmd, env=env, check=True)
        fail('already exists')
        slim = home / ('small-' + kind)
        subprocess.run([*cmd[:-1], slim, '--no-launch'], env=env, check=True)
        assert not (slim / 'launch').exists()
        assert not (slim / other).exists()
        doctor = [sys.executable, Path(__file__).with_name('dependencies.py'), '--doctor', slim]
        subprocess.run(doctor, check=True)
        plugin = slim / kind / ('librmw_cyclonedds_cpp.so' if kind == 'cyclone' else 'librmw_fastrtps_cpp.so')
        plugin.rename(home / 'hidden-plugin')
        result = subprocess.run(doctor, capture_output=True, text=True)
        assert result.returncode and plugin.name in result.stderr, result
        (home / 'hidden-plugin').rename(plugin)
        shutil.rmtree(source)
        (home / kind).unlink()
        output = subprocess.check_output([slim / 'ros4d', 'run', 'probe', '--domain', '82'],
                                         env=env, text=True, timeout=15)
        assert 'PASS start=40 Reading=41 workers=2' in output, output
        assert not (out / other).exists()
        assert (out / "LICENSE").read_bytes() == (build / "runtime/LICENSE").read_bytes()
        assert (out / "rosd").samefile(out / "ros4d")
        assert not (out / 'app/bench').exists()
        for mode, arg, value in [('run', 'probe', 40), ('launch', 'demo.launch.py', 42)]:
            result = subprocess.check_output(
                [out / 'ros4d', mode, 'ros4d_examples', arg, '--domain', '82'],
                env=env, text=True, stderr=subprocess.STDOUT, timeout=20)
            assert f'PASS start={value} Reading={value+1} workers=2' in result, result
            assert '[ERROR]' not in result, result
