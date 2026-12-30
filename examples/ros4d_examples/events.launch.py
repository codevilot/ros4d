from launch import LaunchDescription
from launch.actions import RegisterEventHandler, TimerAction
from launch.event_handlers import OnProcessExit, OnProcessStart
from launch_ros.actions import Node


def generate_launch_description():
    def probe(n, **kwargs):
        return Node(package='ros4d_examples', executable='probe', namespace=f'n{n}',
                    parameters=[{'start': n}], output='screen', **kwargs)
    first = probe(70)
    return LaunchDescription([
        RegisterEventHandler(OnProcessStart(target_action=first, on_start=[probe(71)])),
        RegisterEventHandler(OnProcessExit(target_action=first, on_exit=[
            TimerAction(period=0.3, actions=[
                probe(72, respawn=True, respawn_delay=0.2, respawn_max_retries=1)
            ])
        ])),
        TimerAction(period=0.4, actions=[first]),
    ])
