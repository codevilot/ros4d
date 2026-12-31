"""Exercise real Jazzy service calls in both directions on localhost."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

bundle, prefix = (Path(arg).resolve(strict=True) for arg in sys.argv[1:3])


def node(role, host, kind, domain, home):
    name = 'add_two_ints_' + role
    env = {'HOME': home, 'PATH': '/nonexistent'}
    if not host:
        return [bundle / 'ros4d', 'run', name, '--rmw', kind, '--domain', domain], env
    env.update(ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST', ROS_DOMAIN_ID=domain,
               RMW_IMPLEMENTATION={'cyclone': 'rmw_cyclonedds_cpp', 'fast': 'rmw_fastrtps_cpp'}[kind],
               AMENT_PREFIX_PATH=str(prefix),
               LD_LIBRARY_PATH=f'{prefix}/lib:{prefix}/lib/x86_64-linux-gnu')
    return [prefix / 'lib/demo_nodes_cpp' / name], env


with tempfile.TemporaryDirectory() as home:
    for index, kind in enumerate(('cyclone', 'fast')):
        for host_server in (False, True):
            domain = str(73 + index * 2 + host_server)
            server, env = node('server', host_server, kind, domain, home)
            client, client_env = node('client', not host_server, kind, domain, home)
            with sp.Popen(server, env=env) as process:
                try:
                    output = sp.check_output(client, env=client_env, stderr=sp.STDOUT,
                                             text=True, timeout=15)
                    if 'Result of add_two_ints: 5' not in output or process.poll() is not None:
                        raise RuntimeError(output)
                    print(kind, 'Jazzy server' if host_server else 'ROS4D server', 'OK')
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except sp.TimeoutExpired:
                        process.kill()
