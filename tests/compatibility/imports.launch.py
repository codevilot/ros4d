import importlib
from launch import LaunchDescription

def generate_launch_description():
    for name in ('rclpy', 'std_msgs.msg', 'sensor_msgs.msg', 'geometry_msgs.msg',
                 'tf2_ros', 'nav_msgs.msg', 'trajectory_msgs.msg', 'rosgraph_msgs.msg',
                 'rosbag2_py', 'launch_ros.actions', 'launch_ros.descriptions'):
        try:
            importlib.import_module(name)
            print(name, 'OK')
        except ImportError as e:
            print(name, str(e))
    return LaunchDescription([])
