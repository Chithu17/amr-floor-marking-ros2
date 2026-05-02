import os, xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg        = get_package_share_directory('amr_marking')
    world_file = os.path.join(pkg, 'worlds', 'factory_world.world')
    urdf_file  = os.path.join(pkg, 'urdf',   'amr_robot.urdf.xacro')
    nav2_cfg   = os.path.join(pkg, 'config', 'nav2_params.yaml')
    robot_desc = xacro.process_file(urdf_file).toxml()

    return LaunchDescription([

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(
                get_package_share_directory('gazebo_ros'),
                'launch', 'gazebo.launch.py')),
            launch_arguments={'world': world_file, 'verbose': 'false'}.items()
        ),

        Node(package='robot_state_publisher',
             executable='robot_state_publisher',
             parameters=[{'robot_description': robot_desc, 'use_sim_time': True}]),

        Node(package='gazebo_ros', executable='spawn_entity.py',
             arguments=['-topic','robot_description',
                        '-entity','amr_robot',
                        '-x','-6.0','-y','-5.5','-z','0.12'],
             output='screen'),

        Node(package='slam_toolbox',
             executable='async_slam_toolbox_node',
             name='slam_toolbox',
             parameters=[nav2_cfg, {'use_sim_time': True}],
             output='screen'),

        TimerAction(period=5.0, actions=[
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(os.path.join(
                    get_package_share_directory('nav2_bringup'),
                    'launch', 'navigation_launch.py')),
                launch_arguments={
                    'params_file': nav2_cfg,
                    'use_sim_time': 'True'
                }.items())
        ]),

        TimerAction(period=7.0, actions=[
            Node(package='rviz2', executable='rviz2',
                 name='rviz2', output='screen')
        ]),

        TimerAction(period=20.0, actions=[
            Node(package='amr_marking',
                 executable='waypoint_executor',
                 name='waypoint_executor',
                 output='screen')
        ]),
    ])
