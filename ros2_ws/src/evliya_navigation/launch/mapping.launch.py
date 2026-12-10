"""
EVLİYA – HARİTALAMA modu (ödevin 1. adımı).

Tek komutla:  müze dünyası + robot + slam_toolbox + RViz
  ros2 launch evliya_navigation mapping.launch.py

⚠ Haritalama sırasında Gazebo penceresinde robotu veya eserleri fareyle SÜRÜKLEMEYİN:
  robot tekerlek dönmeden yer değiştirirse odometri bunu göremez ve harita bozulur.
  (İsterseniz gazebo_arayuz:=false ile Gazebo penceresiz çalışır.)

Robotu gezdirmek için ikinci bir terminalde:
  ros2 run teleop_twist_keyboard teleop_twist_keyboard

Harita bitince (üçüncü terminalde) kaydetmek için:
  ros2 run nav2_map_server map_saver_cli -f /ws/ros2_ws/src/evliya_navigation/maps/muze_haritasi \
      --ros-args -p use_sim_time:=true

Ne olur?
  - robot.launch.py: Gazebo (muze.sdf) + robot + köprü + RViz (haritalama.rviz)
  - slam_toolbox (online async): /scan + odom → TF'yi okuyup /map haritasını üretir
    ve map → odom dönüşümünü yayınlar. Böylece TF ağacı tamamlanır:
        map → odom → base_link → lidar_link
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    nav_pkg = get_package_share_directory('evliya_navigation')
    slam_pkg = get_package_share_directory('slam_toolbox')

    x = LaunchConfiguration('x')
    y = LaunchConfiguration('y')
    yaw = LaunchConfiguration('yaw')
    argumanlar = [
        # Varsayılan başlangıç: giriş holündeki şarj istasyonunun önü
        DeclareLaunchArgument('x', default_value='1.2', description='Başlangıç x (m)'),
        DeclareLaunchArgument('y', default_value='2.0', description='Başlangıç y (m)'),
        DeclareLaunchArgument('yaw', default_value='0.0', description='Başlangıç yönü (rad)'),
        DeclareLaunchArgument('gazebo_arayuz', default_value='true',
                              description='false: Gazebo penceresi açılmaz (daha hızlı)'),
    ]

    # 1) Simülasyon + robot + RViz (ortak launch dosyası)
    robot = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(nav_pkg, 'launch', 'robot.launch.py')),
        launch_arguments={
            'dunya': 'muze.sdf',
            'x': x, 'y': y, 'yaw': yaw,
            'rviz': 'true',
            'gazebo_arayuz': LaunchConfiguration('gazebo_arayuz'),
            'rviz_ayari': os.path.join(nav_pkg, 'rviz', 'haritalama.rviz'),
        }.items(),
    )

    # 2) slam_toolbox: paketin kendi launch dosyasını BİZİM ayar dosyamızla başlatıyoruz
    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(slam_pkg, 'launch', 'online_async_launch.py')),
        launch_arguments={
            'slam_params_file': os.path.join(nav_pkg, 'config', 'slam_toolbox.yaml'),
            'use_sim_time': 'true',
        }.items(),
    )

    return LaunchDescription(argumanlar + [robot, slam])
