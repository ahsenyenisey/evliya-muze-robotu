"""
EVLİYA – KONUM BULMA modu (ödevin 2. adımı).

Tek komutla:  müze dünyası + robot + kayıtlı harita + AMCL + RViz  (SLAM YOK)
  ros2 launch evliya_navigation lokalizasyon.launch.py

Robotu gezdirmek için ikinci bir terminalde:
  ros2 run teleop_twist_keyboard teleop_twist_keyboard

YANLIŞ BAŞLANGIÇ TESTİ: robot Salon 2'de doğar, AMCL'e Salon 1'de olduğu söylenir:
  ros2 launch evliya_navigation lokalizasyon.launch.py x:=9.8 y:=8.0 \
      baslangic_x:=2.1 baslangic_y:=6.0

⚠ İki ayrı koordinat sistemi var:
  x, y, yaw             : robotun Gazebo'da GERÇEKTEN doğduğu yer → DÜNYA koordinatı
  baslangic_x, _y, _yaw : AMCL'e "buradasın" dediğimiz yer        → HARİTA koordinatı
  harita = dünya - (1.2, 2.0)

Ne olur?
  - robot.launch.py  : Gazebo (muze.sdf) + robot + köprü + RViz (konum_bulma.rviz)
  - map_server       : kayıtlı haritayı okuyup /map olarak yayınlar
  - amcl             : /scan + odom → TF + /map ile konumu tahmin eder, parçacıkları
                       /particle_cloud'a, map → odom dönüşümünü TF'ye yayınlar:
                           map → odom → base_link → lidar_link
  - lifecycle_manager: map_server ve amcl'i sırayla hazırlayıp çalıştırır

Hüseyin için: navigation.launch.py bu dosyayı rviz:=false ile içine alabilir.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterFile, ParameterValue


def generate_launch_description():
    nav_pkg = get_package_share_directory('evliya_navigation')

    argumanlar = [
        # Robotun gerçekten doğduğu yer (DÜNYA). Varsayılan: şarj istasyonunun önü
        DeclareLaunchArgument('x', default_value='1.2', description='Dünyada doğduğu x (m)'),
        DeclareLaunchArgument('y', default_value='2.0', description='Dünyada doğduğu y (m)'),
        DeclareLaunchArgument('yaw', default_value='0.0', description='Dünyada doğduğu yön (rad)'),
        # AMCL'e söylenen yer (HARİTA). Varsayılan: şarj istasyonu, yani doğru konum
        DeclareLaunchArgument('baslangic_x', default_value='0.0',
                              description="AMCL'e söylenen x (m, harita koordinatı)"),
        DeclareLaunchArgument('baslangic_y', default_value='0.0',
                              description="AMCL'e söylenen y (m, harita koordinatı)"),
        DeclareLaunchArgument('baslangic_yaw', default_value='0.0',
                              description="AMCL'e söylenen yön (rad, harita koordinatı)"),
        DeclareLaunchArgument('gazebo_arayuz', default_value='true',
                              description='false: Gazebo penceresi açılmaz (daha hızlı)'),
        DeclareLaunchArgument('rviz', default_value='true', description='RViz açılsın mı'),
        DeclareLaunchArgument('rviz_ayari',
                              default_value=os.path.join(nav_pkg, 'rviz', 'konum_bulma.rviz'),
                              description='RViz ayar dosyası'),
    ]

    # 1) Simülasyon + robot + RViz (ortak launch dosyası)
    robot = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(nav_pkg, 'launch', 'robot.launch.py')),
        launch_arguments={
            'dunya': 'muze.sdf',
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'yaw': LaunchConfiguration('yaw'),
            'rviz': LaunchConfiguration('rviz'),
            'gazebo_arayuz': LaunchConfiguration('gazebo_arayuz'),
            'rviz_ayari': LaunchConfiguration('rviz_ayari'),
        }.items(),
    )

    # allow_substs: yaml içindeki $(find-pkg-share ...) ifadesi gerçek klasör yoluna çevrilsin
    ayarlar = ParameterFile(os.path.join(nav_pkg, 'config', 'amcl.yaml'), allow_substs=True)

    # 2) Kayıtlı harita
    harita = Node(
        package='nav2_map_server',
        executable='map_server',
        name='map_server',
        parameters=[ayarlar],
        output='screen',
    )

    # 3) AMCL: sondaki sözlük, yaml'daki başlangıç konumunun yerine geçer
    amcl = Node(
        package='nav2_amcl',
        executable='amcl',
        name='amcl',
        parameters=[ayarlar, {
            'initial_pose.x': ParameterValue(LaunchConfiguration('baslangic_x'), value_type=float),
            'initial_pose.y': ParameterValue(LaunchConfiguration('baslangic_y'), value_type=float),
            'initial_pose.yaw': ParameterValue(LaunchConfiguration('baslangic_yaw'),
                                               value_type=float),
        }],
        output='screen',
    )

    # 4) Nav2 düğümleri "lifecycle" düğümüdür: açılınca beklerler, biri onları
    #    configure → activate adımlarından geçirmelidir. Bu işi yönetici yapıyor.
    #    Sıra önemli: önce harita, sonra haritayı kullanan AMCL.
    yonetici = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_localization',
        parameters=[{'use_sim_time': True,
                     'autostart': True,
                     'node_names': ['map_server', 'amcl']}],
        output='screen',
    )

    return LaunchDescription(argumanlar + [robot, harita, amcl, yonetici])
