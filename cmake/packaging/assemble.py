"""Stage disjoint runtime and example trees. No ROS process runs at build time."""
from pathlib import Path
import fcntl
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SYSTEM = Path('/usr/lib/x86_64-linux-gnu')
RUNTIME_APPS = ('tf2_ros/static_transform_publisher', 'tf2_ros/tf2_echo',
                'rclcpp_components/component_container', 'rclcpp_components/component_container_mt')
EXAMPLE_APPS = ('examples_rclcpp_minimal_timer/timer_lambda',
                'intra_process_demo/two_node_pipeline', 'intra_process_demo/cyclic_pipeline',
                'lifecycle/lifecycle_talker', 'lifecycle/lifecycle_service_client',
                'demo_nodes_cpp/add_two_ints_client', 'demo_nodes_cpp/add_two_ints_server',
                'action_tutorials_cpp/fibonacci_action_client',
                'action_tutorials_cpp/fibonacci_action_server')


def copy(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def register(prefix, package):
    index = prefix / 'share/ament_index/resource_index/packages'
    index.mkdir(parents=True, exist_ok=True)
    (index / package).touch()


def application(root, package, src, prefix='ros'):
    copy(src, root / 'app' / src.name)
    register(root / prefix, package)
    directory = root / prefix / 'lib' / package
    directory.mkdir(parents=True, exist_ok=True)
    (directory / src.name).symlink_to('../../../app/' + src.name)


def libraries(root, lib, layer):
    for name in (HERE / 'manifests' / f'{layer}.libs').read_text().splitlines():
        group, soname = name.split('/')
        if group == 'system' or soname.startswith('libconsole_bridge.'):
            source = SYSTEM / soname
        else:
            source = lib / soname
            if not source.is_file():
                source = lib / SYSTEM.name / soname
        copy(source, root / name)


def launch(root, prefix, bundled):
    dest = root / 'launch'
    py = prefix / 'lib/python3.12/site-packages'
    packages = '''ament_index_python builtin_interfaces composition_interfaces launch
        launch_ros launch_xml launch_yaml lifecycle_msgs osrf_pycommon rcl_interfaces
        rclpy ros2launch rosidl_parser rpyutils'''.split()
    sources = [py / name for name in packages] + sorted(py.glob('launch*-*.egg-info'))
    sources += [Path('/usr/lib/python3/dist-packages') / name for name in ('lark', 'packaging', 'yaml')]
    for folder in sources:
        target = dest / 'python' / folder.name
        if folder.is_dir():
            # Launch only uses message definitions. Generated Python ROSIDL
            # extensions need a separate rclpy runtime and libpython.
            ignore = shutil.ignore_patterns('__pycache__', '*.pyc', '*_s__rosidl_*.so')
            shutil.copytree(folder, target, ignore=ignore)
        else:
            copy(folder, target)
    shutil.copytree(prefix / 'share/launch', dest / 'share/launch')
    register(dest, 'launch')
    for name in ('launch-runner.py', 'freeze_launch.py'):
        copy(ROOT / 'src/launch' / name, dest / name)
    if bundled:
        subprocess.run([sys.executable, '-I', '-S', HERE / 'bundle-python.py', dest], check=True)
        modules = sorted((dest / 'lib/python3.12/lib-dynload').glob('*.so'))
        deps = subprocess.check_output(['ldd', dest / 'bin/python3.12', *modules],
                                       text=True, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        if 'not found' in deps:
            raise RuntimeError(deps)
        for line in deps.splitlines():
            words = line.split()
            if len(words) >= 3 and words[1] == '=>' and words[2].startswith('/'):
                src = Path(words[2])
                if not (root / 'system' / src.name).exists():
                    copy(src, dest / 'lib' / src.name)
    subprocess.run([sys.executable, '-I', '-S', HERE / 'compact-launch.py', dest], check=True)


def runtime(root, prefix, out, profile):
    copy(ROOT / "LICENSE", root / "LICENSE")
    for name in ('app', 'fallback', 'ros', 'system', 'cyclone', 'fast'):
        (root / name).mkdir(parents=True)
    copy(out / 'cargo/release/ros4d', root / 'run')
    copy(out / 'dds-domain', root / 'dds-domain')
    for link in ('ros4d', 'rosd', 'run-plan'):
        (root / link).symlink_to('run')
    (root / 'fallback/ros2').symlink_to('../run')
    register(root / 'cyclone', 'rmw_cyclonedds_cpp')
    register(root / 'fast', 'rmw_fastrtps_cpp')
    libraries(root, prefix / 'lib', 'base')
    if profile == 'minimal':
        copy(out / 'fixtures/bin/bench', root / 'app/bench')
        return
    libraries(root, prefix / 'lib', 'runtime')
    for pair in RUNTIME_APPS:
        application(root, pair.split('/')[0], prefix / 'lib' / pair)
    launch(root, prefix, profile == 'standard')
    files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() or p.is_symlink())
    (root / "runtime.list").write_text("\n".join(files) + "\n")


def examples(root, prefix, out):
    libraries(root, prefix / 'lib', 'examples')
    for pair in EXAMPLE_APPS:
        application(root, pair.split('/')[0], prefix / 'lib' / pair)
    copy(out / 'fixtures/bin/bench', root / 'app/bench')
    lib = out / 'fixtures/lib'
    application(root, 'ros4d_examples', lib / 'ros4d_examples/probe', 'launch')
    for file in lib.glob('libros4d_examples__rosidl_*.so'):
        if not file.name.endswith('_py.so'):
            dest = 'fast' if 'fastrtps' in file.name else 'ros'
            copy(file, root / dest / file.name)
    for file in (ROOT / 'examples/ros4d_examples').glob('*.launch.*'):
        copy(file, root / 'launch/share/ros4d_examples/launch' / file.name)


def publish(stage, out, names):
    # Keep backups outside the temporary tree so that even a failed rollback
    # leaves the previous build recoverable.
    backup = out / '.ros4d-previous'
    backup.mkdir()
    undo = []
    try:
        for name in names:
            target = out / name
            if target.exists():
                target.rename(backup / name)
                undo.append((backup / name, target))
            (stage / name).rename(target)
            undo.append((target, stage / name))
        (out / '.ros4d-staging').touch()
    except BaseException:
        for src, dst in reversed(undo):
            src.rename(dst)
        backup.rmdir()
        raise
    shutil.rmtree(backup)


def assemble(prefix, out, profile, with_examples):
    with (out / '.ros4d-lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assemble_locked(prefix, out, profile, with_examples)


def assemble_locked(prefix, out, profile, with_examples):
    # Refuse to replace an unrelated directory on the first build.
    marker = out / '.ros4d-staging'
    names = ('runtime', 'examples', 'portable')
    if (out / '.ros4d-previous').exists():
        raise FileExistsError('Inspect interrupted build in .ros4d-previous before retrying')
    for name in names:
        dest = out / name
        if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
            raise FileExistsError(f'Not a managed staging directory: {dest}')
    if not marker.is_file() and any((out / name).exists() for name in names):
        raise FileExistsError('Choose a fresh CMake build directory')
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage = Path(temp)
        runtime(stage / 'runtime', prefix, out, profile)
        (stage / 'examples').mkdir()
        if with_examples:
            examples(stage / 'examples', prefix, out)
        for item in (stage / 'examples').rglob('*'):
            other = stage / 'runtime' / item.relative_to(stage / 'examples')
            if other.is_symlink() or (other.exists() and
                    (item.is_symlink() or not item.is_dir() or not other.is_dir())):
                raise FileExistsError(f'Package overlap: {item.relative_to(stage / "examples")}')
        # A local edit in the test bundle must never mutate the package inputs.
        for part in names[:2]:
            shutil.copytree(stage / part, stage / 'portable', symlinks=True,
                            dirs_exist_ok=True)
        publish(stage, out, names)


if __name__ == '__main__':
    assemble(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4] == 'ON')
