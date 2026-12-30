from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("start", default_value="42"),
        Node(package="ros4d_examples", executable="probe", output="screen",
             parameters=[{"start": LaunchConfiguration("start")}]),
    ])
