"""Evaluate after startup on the target machine."""
import os
from launch import LaunchDescription
from launch.actions import OpaqueFunction, TimerAction
from launch_ros.actions import Node


def choose(context):
    value = int(os.environ.get('ROSS_READING', '80'))
    return [Node(package='ros4d_examples', executable='probe', output='screen',
                 parameters=[{'start': value}])]


def generate_launch_description():
    return LaunchDescription([TimerAction(period=0.2, actions=[OpaqueFunction(function=choose)])])
