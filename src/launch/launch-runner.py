import os
import re
import shlex
import sys
from pathlib import Path

prefix = Path(__file__).resolve().parent
sys.path.insert(0, str(prefix / 'python'))
if (prefix / "launch.zip").is_file():
    sys.path.insert(0, str(prefix / "launch.zip"))
    # zipimport cannot load native extensions. Look up only their exact
    # qualified names under the bundle, after ordinary importers.
    from importlib.machinery import EXTENSION_SUFFIXES
    from importlib.util import spec_from_file_location

    class NativeExtension:
        @classmethod
        def find_spec(cls, fullname, path=None, target=None):
            if not path or not all(part.isidentifier() for part in fullname.split('.')):
                return None
            stem = prefix.joinpath('python', *fullname.split('.'))
            for suffix in EXTENSION_SUFFIXES:
                file = stem.with_suffix(suffix)
                if file.is_file():
                    return spec_from_file_location(fullname, file)
            return None

    sys.meta_path.append(NativeExtension)
from ros2launch.api import launch_a_launch_file, get_share_file_path_from_package

args = sys.argv[1:]
if args[0] == "--freeze":
    sys.path.insert(0, str(prefix))
    from freeze_launch import freeze
    freeze(prefix, *args[1:])
    sys.exit(0)
path = Path(args.pop(0))
if not path.is_file():
    if not args:
        sys.exit("Expected a launch file or PACKAGE FILE")
    path = Path(get_share_file_path_from_package(
        package_name=str(path), file_name=args.pop(0)))
# The kernel follows a node's absolute PT_INTERP path. In a scratch image
# the loader lives only under our bundle. Jazzy applies this prefix to
# matching executable basenames, leaving user-specified prefixes alone.
if not any(a.startswith(('launch-prefix:=', 'launch-prefix-filter:=')) for a in args):
    apps = []
    shared_app = os.environ.pop('ROS4D_SHARED_APP', None)
    app_dir = Path(shared_app) if shared_app else prefix.parent / 'app'
    for executable in sorted(app_dir.iterdir()):
        if executable.is_file() and os.access(executable, os.X_OK):
            with executable.open('rb') as stream:
                if stream.read(4) == b'\x7fELF':
                    apps.append(re.escape(executable.name))
    if apps:
        loader = str(prefix.parent / 'system/ld-linux-x86-64.so.2')
        command = shlex.join([loader, *([] if shared_app else ['--inhibit-cache']), '--library-path',
                              os.environ['LD_LIBRARY_PATH']])
        args += ['launch-prefix:=' + command, 'launch-prefix-filter:=^(?:' + '|'.join(apps) + ')$']

sys.exit(launch_a_launch_file(launch_file_path=str(path.resolve()),
                             launch_file_arguments=args))
