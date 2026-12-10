# EVLİYA – Müze Gece Devriyesi Robotu

BIMU4101 – Introduction to Mobile Robotics, Final Projesi.

EVLİYA, müze kapandıktan sonra salonları sırayla dolaşan özgün tasarımlı, yuvarlak gövdeli bir devriye robotudur.
Önce müzenin haritasını çıkarır (SLAM), sonra bu haritada kendi konumunu bulur (AMCL) ve
Nav2 ile hedef salonlara kendi yolunu bularak gider.

- ROS 2 Lyrical + Gazebo Jetty
- Haritalama: slam_toolbox
- Konum bulma ve navigasyon: Nav2 (AMCL, planlayıcılar, costmap'ler)

## Ortamı başlatma (macOS / Linux / Windows-WSL)

```bash
./baslat.sh      # imajı derler, konteyneri açar, tarayıcıda masaüstünü açar
./terminal.sh    # konteynerin içinde terminal açar
./durdur.sh      # konteyneri kapatır (dosyalar silinmez)
```

Masaüstü adresi: http://localhost:6080/vnc.html

## Derleme (konteyner terminalinde, ./terminal.sh)

```bash
cd /ws/ros2_ws
colcon build --symlink-install
source install/setup.bash
```

## 1) Haritalama (slam_toolbox)

```bash
ros2 launch evliya_navigation mapping.launch.py            # müze + robot + SLAM + RViz
ros2 run teleop_twist_keyboard teleop_twist_keyboard       # 2. terminal: robotu gezdir
```

Harita RViz'de canlı oluşur. Bitince (3. terminal) kaydedin:

```bash
ros2 run nav2_map_server map_saver_cli \
    -f /ws/ros2_ws/src/evliya_navigation/maps/muze_haritasi --ros-args -p use_sim_time:=true
```

> Haritalama sırasında Gazebo penceresinde robotu fareyle sürüklemeyin; odometri bunu göremez ve
> harita bozulur. İsterseniz `gazebo_arayuz:=false` ile Gazebo penceresiz çalışır.

Kayıtlı harita: `ros2_ws/src/evliya_navigation/maps/muze_haritasi.pgm` + `.yaml` (5 cm çözünürlük).

![Kayıtlı harita](docs/img/kayitli_harita.png)

> Konum bulma ve navigasyon adımları eklenecektir.
