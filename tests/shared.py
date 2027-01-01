"""Check an application-only tree against a separate, movable runtime."""
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

build = Path(sys.argv[1]).resolve()


def run(*args, error=None):
    result = sp.run(args, env=env, text=True, stdout=sp.PIPE, stderr=sp.STDOUT, timeout=20)
    if error is None:
        assert result.returncode == 0, (args, result.stdout)
    else:
        assert result.returncode != 0 and error in result.stdout, (args, result.stdout)
    return result.stdout


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    env = {'HOME': tmp, 'PATH': '/nonexistent'}
    runtime = home / 'runtime'
    shutil.copytree(build / 'runtime', runtime, symlinks=True)
    cli = runtime / 'ros4d'
    source = home / 'install'
    for kind, wrong in [('cyclone', 'fast'), ('fast', 'cyclone')]:
        shutil.copytree(build / 'fixtures', source)
        out = home / kind
        run(cli, 'pack', source, '--shared', '--dds', kind, '-o', out)
        shutil.rmtree(source)
        moved = out.rename(home / ('moved ' + kind))
        assert sorted(p.name for p in moved.iterdir()) == ['app', 'ros', 'ros4d.shared']
        cmd = [cli, '--bundle', moved]
        assert 'Resolved startup' in run(*cmd, 'check')
        assert 'ros4d_examples probe' in run(*cmd, 'pkg', 'executables')
        assert 'PASS start=40' in run(*cmd, 'run', 'ros4d_examples', 'probe', '--domain', '81')
        output = run(*cmd, 'launch', 'ros4d_examples', 'demo.launch.py', '--domain', '81')
        assert 'PASS start=42' in output and '[ERROR]' not in output, output
        run(*cmd, 'run', 'probe', '--rmw', wrong, error='requires --rmw')
        run(*cmd, '--lib-dir', '.', 'check', error='absolute path')
        run(*cmd, '--lib-dir', home / 'absent', 'check', error='Directory')
        (runtime / kind).rename(home / 'hidden')
        run(*cmd, 'check', error='Install a ROS4D runtime')
        (home / 'hidden').rename(runtime / kind)
        (moved / 'ros4d.shared').write_text('9.9.9 fast run')
        run(*cmd, 'check', error='requires ROS4D 9.9.9')

    # A leaf and its parent live in two independent directories on the target.
    marker = source / 'share/ament_index/resource_index/packages'
    marker.mkdir(parents=True)
    (marker / 'sample').touch()
    exe = source / 'lib/sample/tool'
    exe.parent.mkdir(parents=True)
    first, second = home / 'first', home / 'second'
    first.mkdir()
    second.mkdir()

    def compile_c(code, output, *args):
        sp.run(['cc', '-x', 'c', '-', '-o', output, *args], input=code, text=True, check=True)

    compile_c('int leaf(void){return 42;}', second / 'libros4d_leaf.so', '-shared', '-fPIC')
    compile_c('int leaf(void); int answer(void){return leaf();}', first / 'libros4d_parent.so',
              '-shared', '-fPIC', '-L', second, '-lros4d_leaf')
    compile_c('#include <stdio.h>\nint answer(void); int main(){printf("%d",answer());}',
              exe, '-L', first, '-lros4d_parent', '-Wl,-rpath-link,' + str(second))
    pack = [cli, 'pack', source, '--dds', 'cyclone', '--no-launch', '-o', home / 'tool']
    run(*pack, error='needs missing library')
    run(*pack, '--shared', '--require-lib', '../bad.so', error='library filename')
    assert 'libros4d_parent.so' in run(*pack, '--shared')
    cmd = [cli, '--bundle', home / 'tool']
    run(*cmd, 'check', error='libros4d_parent.so')
    run(*cmd, '--lib-dir', first, 'check', error='libros4d_leaf.so')
    full = [*cmd, '--lib-dir', first, '--lib-dir', second]
    run(*full, 'check')
    assert run(*full, 'run', 'sample', 'tool') == '42'
    run(*full, 'launch', 'sample', 'x.py', error='--no-launch')
    run(*cmd, 'run', 'tool', error='libros4d_parent.so')
    # Declared dlopen dependencies must be checked before node startup.
    plugin = home / 'plugin'
    run(*pack[:-1], plugin, '--shared', '--require-lib', 'libros4d_leaf.so')
    run(cli, '--bundle', plugin, 'check', error='Missing declared plugin')
    run(cli, '--bundle', plugin, 'run', 'tool', error='Missing declared plugin')
    run(cli, '--bundle', plugin, '--lib-dir', first, '--lib-dir', second, 'check')
    shutil.copy2(runtime / 'ros/librclcpp.so', source / 'lib/librclcpp.so')
    run(*pack[:-1], home / 'collision', '--shared', error='Runtime library conflict')
