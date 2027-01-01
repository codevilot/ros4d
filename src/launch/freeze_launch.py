"""Resolve a trusted, static ROS Jazzy launch description on the build machine."""
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from launch import LaunchContext
from launch.actions import DeclareLaunchArgument, ExecuteLocal, RegisterEventHandler, TimerAction
from launch.event_handlers import OnProcessExit, OnProcessStart
from launch.utilities import type_utils
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch_ros.actions import Node
from ros2launch.api import get_share_file_path_from_package


def resolve(node, context, app_dir):
    # Let Jazzy resolve substitutions, remappings and parameter files, but
    # intercept the process boundary before any node is started.
    with patch.object(ExecuteLocal, 'execute', ExecuteLocal.prepare):
        node.execute(context)
    desc = node.process_description
    if (node.shell or desc.final_cwd is not None or desc.final_env != dict(context.environment)
            or callable(node._ExecuteLocal__on_exit)):
        sys.exit('Dynamic process options require full Launch')
    exe, *args = desc.final_cmd
    target = Path(exe).resolve(strict=True)
    if target.parent != app_dir or not os.access(target, os.X_OK):
        sys.exit(f'Node must resolve to a bundled executable: {exe}')
    return [target.name, *args]


def freeze(prefix, output, filename, *args):
    dest = Path(output).absolute()
    if dest.exists() or dest.suffix not in ('.ros4d', '.rosd', '.ross'):
        sys.exit('Choose a new output directory ending in .ros4d')
    if not Path(filename).is_file():
        if not args:
            sys.exit('Expected FILE or PACKAGE FILE')
        filename = get_share_file_path_from_package(package_name=filename, file_name=args[0])
        args = args[1:]
    context = LaunchContext()
    supplied = {}
    for item in args:
        key, sep, value = item.partition(':=')
        if not sep or not key or key in supplied:
            sys.exit(f'Invalid or duplicate launch argument: {item}')
        supplied[key] = value
    context.launch_configurations.update(supplied)
    declared = set()
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=dest.parent) as staging:
        tempfile.tempdir = tmp
        out = Path(staging) / dest.name
        out.mkdir()
        source = AnyLaunchDescriptionSource(str(Path(filename).resolve()))
        nodes = {}
        events = []
        handlers = []
        def delay(value):
            seconds = type_utils.perform_typed_substitution(context, value, float)
            if not math.isfinite(seconds) or not 0 <= seconds <= 2147483647:
                sys.exit('Invalid timer period')
            return seconds

        def collect(entities, trigger='boot', target=None, after=0.0):
            for entity in entities:
                if type(entity) not in (Node, DeclareLaunchArgument, TimerAction, RegisterEventHandler):
                    sys.exit(f'{type(entity).__name__} requires full Launch')
                if entity.condition is not None and not entity.condition.evaluate(context):
                    continue
                if type(entity) is DeclareLaunchArgument:
                    if target is not None or after:
                        sys.exit('Deferred declarations require full Launch')
                    entity.execute(context)
                    declared.add(entity.name)
                elif type(entity) is TimerAction:
                    collect(entity.actions, trigger, target, after + delay(entity.period))
                elif type(entity) is RegisterEventHandler:
                    handler = entity.event_handler
                    if target is not None or after or type(handler) not in (OnProcessStart, OnProcessExit):
                        sys.exit('Only top-level OnProcessStart/Exit handlers can be frozen')
                    parent = handler._OnActionEventBase__action_matcher
                    children = handler._OnActionEventBase__actions_on_event
                    if type(parent) is not Node or not children:
                        sys.exit('Callback or wildcard handlers require full Launch')
                    handlers.append((children, 'exit' if type(handler) is OnProcessExit else 'start', parent))
                else:
                    if entity in nodes:
                        sys.exit('Repeated node objects require full Launch')
                    argv = resolve(entity, context, (prefix.parent / 'app').resolve())
                    index = len(nodes) + 1
                    nodes[entity] = index
                    retries = entity._ExecuteLocal__respawn_max_retries if entity._ExecuteLocal__respawn else 0
                    if not isinstance(retries, int) or retries < -1:
                        sys.exit('Invalid respawn_max_retries')
                    retry_delay = delay(float(entity._ExecuteLocal__respawn_delay or 0))
                    events.append((index, trigger, target, after, retries, retry_delay))
                    for i, arg in enumerate(argv):
                        if i and argv[i - 1] == '--params-file':
                            name = f'params-{index}-{i}.yaml'
                            shutil.copyfile(arg, out / name)
                            argv[i] = name
                    with (out / f'{index:06}.argv').open('xb') as f:
                        for arg in argv:
                            if '\0' in arg:
                                sys.exit('Invalid launch argument')
                            f.write(os.fsencode(arg) + b'\0')
                    on_exit = entity._ExecuteLocal__on_exit
                    if on_exit:
                        handlers.append((on_exit if isinstance(on_exit, (list, tuple)) else [on_exit],
                                         'exit', entity))

        collect(source.get_launch_description(context).entities)
        while handlers:
            ready = [h for h in handlers if h[2] in nodes]
            if not ready:
                sys.exit('Event target missing or cyclic')
            for children, action, parent in ready:
                handlers.remove((children, action, parent))
                if parent._ExecuteLocal__respawn:
                    sys.exit('Handlers on respawning targets require full Launch')
                collect(children, action, parent)
        count = len(nodes)
        if any(trigger != 'boot' or wait or retries for _, trigger, _, wait, retries, _ in events):
            with (out / 'events').open('x') as f:
                for index, trigger, target, wait, retries, interval in events:
                    print(index, trigger, nodes.get(target, 0), f'{wait:.9f}', retries,
                          f'{interval:.9f}', file=f)
        if not count or supplied.keys() - declared:
            sys.exit('Expected active nodes and only declared launch arguments')
        out.rename(dest)
    print(f'Prepared {count} node(s) in {dest}')
