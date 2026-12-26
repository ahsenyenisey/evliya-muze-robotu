"""
EVLİYA – ortak temel launch dosyası: simülasyon + robot.

Bunu tek başına (Aşama 2: sürüş testi) ya da mapping.launch.py ve
navigation.launch.py'nin içinden çağırıyoruz. Böylece dünya, robot ve köprü
ayarları tek yerde duruyor; iki mod da aynı robotu aynı şekilde başlatıyor.

Başlattıkları:
  1) Gazebo + seçilen dünya
  2) robot_state_publisher : Xacro modelini okuyup /robot_description ve
                             parçalar arası sabit TF'leri yayınlar (base_link → lidar_link ...)
  3) Spawn                 : Robotu Gazebo'daki dünyaya ekler
  4) ros_gz_bridge         : Gazebo <-> ROS 2 topic köprüsü (config/kopru.yaml)
  5) RViz (isteğe bağlı)   : rviz:=true ise

Çalıştırma:
  ros2 launch evliya_navigation robot.launch.py rviz:=true                  # boş test dünyası
  ros2 launch evliya_navigation robot.launch.py dunya:=muze.sdf rviz:=true  # başka dünya
  ros2 launch evliya_navigation robot.launch.py x:=1.0 y:=2.0 yaw:=1.57     # başlangıç konumu
  ros2 launch evliya_navigation robot.launch.py gazebo_arayuz:=false        # Gazebo penceresiz (daha hızlı)
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    desc_pkg = get_package_share_directory('evliya_description')
    nav_pkg = get_package_share_directory('evliya_navigation')
    ros_gz_sim_pkg = get_package_share_directory('ros_gz_sim')

    xacro_dosyasi = os.path.join(desc_pkg, 'urdf', 'evliya.urdf.xacro')
    kopru_ayari = os.path.join(nav_pkg, 'config', 'kopru.yaml')

    # ---- Komut satırından değiştirilebilen ayarlar ----
    dunya = LaunchConfiguration('dunya')
    x = LaunchConfiguration('x')
    y = LaunchConfiguration('y')
    yaw = LaunchConfiguration('yaw')
    rviz_ac = LaunchConfiguration('rviz')
    rviz_ayari = LaunchConfiguration('rviz_ayari')

    argumanlar = [
        DeclareLaunchArgument('dunya', default_value='bos_dunya.sdf',
                              description='worlds/ klasöründeki dünya dosyasının adı'),
        DeclareLaunchArgument('x', default_value='0.0', description='Başlangıç x (m)'),
        DeclareLaunchArgument('y', default_value='0.0', description='Başlangıç y (m)'),
        DeclareLaunchArgument('yaw', default_value='0.0', description='Başlangıç yönü (rad)'),
        DeclareLaunchArgument('rviz', default_value='false', description='RViz açılsın mı'),
        DeclareLaunchArgument('gazebo_arayuz', default_value='true',
                              description='false: Gazebo penceresi açılmaz, simülasyon arka planda '
                                          'çalışır (işlemci rahatlar; RViz yine açılır)'),
        DeclareLaunchArgument('rviz_ayari',
                              default_value=os.path.join(desc_pkg, 'rviz', 'evliya.rviz'),
                              description='RViz ayar dosyası'),
    ]

    # Xacro'yu çalıştırıp düz URDF metnine çeviriyoruz
    robot_description = ParameterValue(Command(['xacro ', xacro_dosyasi]), value_type=str)

    # 1) Gazebo: sunucu (fizik + sensörler) ve pencere (GUI) AYRI süreçler.
    #   Birlikte açılınca sunucu bazen pencerenin "hangi dünya?" cevabını beklerken
    #   kilitleniyordu (robot "Requesting list of world names" diye bekleyip doğmuyordu).
    #   Ayrı açınca sunucu pencereyi hiç beklemez.
    #   -r                   : açılır açılmaz simülasyonu başlat (Play'e basmaya gerek yok)
    #   -s / -g              : sadece sunucu / sadece pencere
    #   --render-engine ogre : Hafif render motoru (Ogre1). Konteynerde ekran kartı yok,
    #                          görüntüyü işlemci çiziyor; varsayılan Ogre2 çok ağır kalıyor.
    dunya_yolu = PathJoinSubstitution([nav_pkg, 'worlds', dunya])
    gz_launch = os.path.join(ros_gz_sim_pkg, 'launch', 'gz_sim.launch.py')
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gz_launch),
        launch_arguments={'gz_args': ['-r -s --render-engine ogre ', dunya_yolu]}.items(),
    )
    gazebo_pencere = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gz_launch),
        launch_arguments={'gz_args': '-g --render-engine ogre'}.items(),
        condition=IfCondition(LaunchConfiguration('gazebo_arayuz')),
    )

    # 2) robot_state_publisher
    rsp = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_description,
                     'use_sim_time': True}],
        output='screen',
    )

    # 3) Spawn: /robot_description topic'indeki modeli "evliya" adıyla ekle
    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', 'robot_description', '-name', 'evliya',
                   '-x', x, '-y', y, '-z', '0.01', '-Y', yaw],
        parameters=[{'use_sim_time': True}],   # ödev şartı: bütün düğümler Gazebo saatini kullanır
        output='screen',
    )

    # 4) Köprü
    kopru = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='kopru',
        parameters=[{'config_file': kopru_ayari, 'use_sim_time': True}],
        output='screen',
    )

    # 5) RViz
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', rviz_ayari],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(rviz_ac),
        output='screen',
    )

    return LaunchDescription(argumanlar + [gazebo, gazebo_pencere, rsp, spawn, kopru, rviz])
