"""
EVLİYA – NAVİGASYON modu (ödevin 3. adımı).

Tek komutla:  müze dünyası + robot + kayıtlı harita + konum bulma (AMCL) + Nav2 + RViz
  ros2 launch evliya_navigation navigation.launch.py

Hedef göndermek:
  - RViz'de üstteki "Nav2 Goal" aracıyla haritaya tıklayıp sürükle (yön).
  - Devriye: ros2 run evliya_navigation devriye.py

HARİTADA OLMAYAN ENGEL (nakliye sandığı):
  ros2 launch evliya_navigation navigation.launch.py sandik:=true
  Sandık models/nakliye_sandigi.sdf (60 x 40 x 50 cm). Varsayılan yeri koridorun ortası,
  Salon 1'e giden planın üstü: DÜNYA (3.9, 5.0) = HARİTA (2.7, 3.0). Başka yere koymak için
  sandik_x:=... sandik_y:=... (DÜNYA koordinatı). Sistem açıkken sonradan eklemek için:
  ros2 run ros_gz_sim create -world muze -file \
      $(ros2 pkg prefix evliya_navigation)/share/evliya_navigation/models/nakliye_sandigi.sdf \
      -name nakliye_sandigi -x 3.9 -y 5.0 -z 0

YANLIŞ BAŞLANGIÇ TESTİ (İsa'nın testi, bu launch ile de çalışır):
  ros2 launch evliya_navigation navigation.launch.py x:=9.8 y:=8.0 \
      baslangic_x:=2.1 baslangic_y:=6.0

⚠ İki ayrı koordinat sistemi var (ayrıntı lokalizasyon.launch.py'de):
  x, y, yaw             : robotun Gazebo'da doğduğu yer → DÜNYA koordinatı
  baslangic_x, _y, _yaw : AMCL'e "buradasın" dediğimiz yer → HARİTA koordinatı
  Nav2 hedefleri de HARİTA koordinatındadır.   harita = dünya - (1.2, 2.0)

Ne olur?
  1) lokalizasyon.launch.py (rviz:=false): Gazebo + robot + köprü + map_server + AMCL
  2) Nav2 düğümleri (config/nav2.yaml ile):
       planner_server     : NavFn ile haritada hedefe giden uzun yolu çizer      → /plan
       controller_server  : DWB ile anlık hız komutunu seçer                      → cmd_vel_nav
       smoother_server    : planı yumuşatır
       behavior_server    : takılınca kurtarma (dön, geri git, bekle)
       bt_navigator       : bütün bunları davranış ağacıyla sıraya koyar (hedef al → planla → izle → kurtar)
       waypoint_follower  : birden çok hedefi sırayla gezme
       velocity_smoother  : hız komutunu ivme sınırına göre yumuşatır             → cmd_vel_smoothed
       collision_monitor  : son güvenlik kontrolü                                 → /cmd_vel → Gazebo
  3) lifecycle_manager_navigation: Nav2 düğümlerini sırayla configure → activate eder
  4) RViz (navigasyon.rviz): harita, costmap'ler, global/yerel plan, parçacıklar

Neden nav2_bringup'ın navigation_launch.py'sini değil, düğümleri burada kendimiz başlatıyoruz?
  Lyrical'daki o dosya route_server, docking_server ve following_server'ı da açıyor.
  Bunları kullanmıyoruz; ayarı eksik tek bir düğüm bile lifecycle yöneticisinin bütün
  Nav2'yi açmasını durduruyor ve işlemciyi gereksiz yoruyorlar. Burada hangi düğümün
  neden açıldığı da tek bakışta görülüyor.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription, TimerAction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, SetParameter
from launch_ros.parameter_descriptions import ParameterFile


def generate_launch_description():
    nav_pkg = get_package_share_directory('evliya_navigation')

    argumanlar = [
        # lokalizasyon.launch.py ile aynı argümanlar; aynen ona aktarılıyor
        DeclareLaunchArgument('x', default_value='1.2', description='Dünyada doğduğu x (m)'),
        DeclareLaunchArgument('y', default_value='2.0', description='Dünyada doğduğu y (m)'),
        DeclareLaunchArgument('yaw', default_value='0.0', description='Dünyada doğduğu yön (rad)'),
        DeclareLaunchArgument('baslangic_x', default_value='0.0',
                              description="AMCL'e söylenen x (m, harita koordinatı)"),
        DeclareLaunchArgument('baslangic_y', default_value='0.0',
                              description="AMCL'e söylenen y (m, harita koordinatı)"),
        DeclareLaunchArgument('baslangic_yaw', default_value='0.0',
                              description="AMCL'e söylenen yön (rad, harita koordinatı)"),
        DeclareLaunchArgument('gazebo_arayuz', default_value='true',
                              description='false: Gazebo penceresi açılmaz (daha hızlı)'),
        DeclareLaunchArgument('rviz', default_value='true', description='RViz açılsın mı'),
        # Haritada olmayan engel testi: sandık yalnızca sandik:=true verilince eklenir
        DeclareLaunchArgument('sandik', default_value='false',
                              description='true: nakliye sandığını dünyaya ekle'),
        DeclareLaunchArgument('sandik_x', default_value='3.9',
                              description='Sandığın x konumu (m, DÜNYA koordinatı)'),
        DeclareLaunchArgument('sandik_y', default_value='5.0',
                              description='Sandığın y konumu (m, DÜNYA koordinatı)'),
        DeclareLaunchArgument('nav2_ayari',
                              default_value=os.path.join(nav_pkg, 'config', 'nav2.yaml'),
                              description='Nav2 ayar dosyası'),
    ]

    # 1) Konum bulma (İsa): dünya + robot + harita + AMCL. Kendi RViz'ini açmasın,
    #    navigasyon için ayrı bir RViz ayarı açacağız.
    konum_bulma = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav_pkg, 'launch', 'lokalizasyon.launch.py')),
        launch_arguments={
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'yaw': LaunchConfiguration('yaw'),
            'baslangic_x': LaunchConfiguration('baslangic_x'),
            'baslangic_y': LaunchConfiguration('baslangic_y'),
            'baslangic_yaw': LaunchConfiguration('baslangic_yaw'),
            'gazebo_arayuz': LaunchConfiguration('gazebo_arayuz'),
            'rviz': 'false',
        }.items(),
    )

    # allow_substs: yaml içindeki $(find-pkg-share ...) ifadesi gerçek klasör yoluna çevrilsin
    ayarlar = ParameterFile(LaunchConfiguration('nav2_ayari'), allow_substs=True)

    # Hız komutu zinciri:
    #   controller/behavior ─cmd_vel_nav→ velocity_smoother ─cmd_vel_smoothed→ collision_monitor ─cmd_vel→
    cmd_nav = [('cmd_vel', 'cmd_vel_nav')]

    def nav2_dugumu(paket, calistirilabilir, ad, yonlendirme=None):
        return Node(
            package=paket,
            executable=calistirilabilir,
            name=ad,
            parameters=[ayarlar],
            remappings=yonlendirme or [],
            output='screen',
        )

    nav2_dugumleri = [
        nav2_dugumu('nav2_controller', 'controller_server', 'controller_server', cmd_nav),
        nav2_dugumu('nav2_smoother', 'smoother_server', 'smoother_server'),
        nav2_dugumu('nav2_planner', 'planner_server', 'planner_server'),
        nav2_dugumu('nav2_behaviors', 'behavior_server', 'behavior_server', cmd_nav),
        nav2_dugumu('nav2_bt_navigator', 'bt_navigator', 'bt_navigator'),
        nav2_dugumu('nav2_waypoint_follower', 'waypoint_follower', 'waypoint_follower'),
        nav2_dugumu('nav2_velocity_smoother', 'velocity_smoother', 'velocity_smoother', cmd_nav),
        nav2_dugumu('nav2_collision_monitor', 'collision_monitor', 'collision_monitor'),
    ]

    # 3) Nav2 düğümleri de "lifecycle" düğümü: bu yönetici onları sırayla açar.
    #    (AMCL ve map_server'ı İsa'nın lifecycle_manager_localization'ı açıyor.)
    yonetici = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_navigation',
        parameters=[{'autostart': True,
                     'node_names': ['controller_server', 'smoother_server', 'planner_server',
                                    'behavior_server', 'bt_navigator', 'waypoint_follower',
                                    'velocity_smoother', 'collision_monitor']}],
        output='screen',
    )

    # 4) RViz: navigasyona özel ayar
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', os.path.join(nav_pkg, 'rviz', 'navigasyon.rviz')],
        condition=IfCondition(LaunchConfiguration('rviz')),
        output='screen',
    )

    # 5) Nakliye sandığı: ros_gz_sim'in create programı modeli çalışan "muze" dünyasına ekler.
    #    Dünya muze.sdf olarak sabit kalıyor; sandık simülasyon açıldıktan sonra konuyor.
    sandik = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-world', 'muze',
                   '-file', os.path.join(nav_pkg, 'models', 'nakliye_sandigi.sdf'),
                   '-name', 'nakliye_sandigi',
                   '-x', LaunchConfiguration('sandik_x'),
                   '-y', LaunchConfiguration('sandik_y'),
                   '-z', '0'],
        condition=IfCondition(LaunchConfiguration('sandik')),
        output='screen',
    )

    # Nav2'yi birkaç saniye sonra başlat: önce Gazebo, robot, harita ve AMCL ayağa kalksın,
    # yoksa costmap'ler "map → base_link dönüşümü yok" diye uyarı yağdırır.
    nav2_gecikmeli = TimerAction(period=5.0, actions=nav2_dugumleri + [yonetici])

    return LaunchDescription(argumanlar + [
        # use_sim_time bu dosyadaki bütün düğümlere (ödev şartı); yaml'da da ayrıca var
        SetParameter('use_sim_time', True),
        # scoped=True: İsa dosyasına verdiğimiz rviz:=false ayarı dışarı sızıp bizim RViz'imizi de kapatmasın
        GroupAction([konum_bulma], scoped=True),
        nav2_gecikmeli,
        # Sandığı da Gazebo dünyası yüklendikten sonra ekle
        TimerAction(period=5.0, actions=[sandik]),
        rviz,
    ])
