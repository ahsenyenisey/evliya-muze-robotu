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

## 2) Konum bulma (AMCL)

SLAM çalışmaz. Robot, kayıtlı haritada kendi yerini bulur.

```bash
ros2 launch evliya_navigation lokalizasyon.launch.py       # müze + robot + kayıtlı harita + AMCL + RViz
ros2 run teleop_twist_keyboard teleop_twist_keyboard       # 2. terminal: robotu gezdir
```

RViz'deki yeşil oklar AMCL'in konum tahminleridir. Robot gezdikçe gerçek konumun çevresinde toplanırlar.
Oklar açılışta görünmüyorsa robotu biraz sürün ya da **2D Pose Estimate** ile konumu yeniden verin.

### Yanlış başlangıç testi

Robot gerçekte Salon 2'de başlar, AMCL'e ise Salon 1'de olduğu söylenir:

```bash
ros2 launch evliya_navigation lokalizasyon.launch.py \
    x:=9.8 y:=8.0 baslangic_x:=2.1 baslangic_y:=6.0
```

| Argüman | Anlamı |
|---|---|
| `x`, `y`, `yaw` | Robotun Gazebo'da gerçekten başladığı yer (dünya koordinatı) |
| `baslangic_x`, `baslangic_y`, `baslangic_yaw` | AMCL'e söylenen yer (harita koordinatı = dünya − (1,2; 2,0)) |

Robot bu durumdan kendiliğinden kurtulamaz. Kurtarmak için parçacıkları bütün haritaya dağıtın (3. terminal),
sonra robotu yerinde bir tur döndürüp salonda gezdirin:

```bash
ros2 service call /reinitialize_global_localization std_srvs/srv/Empty
```

Diğer yol, RViz'de **2D Pose Estimate** ile robotun yaklaşık doğru yerini ve yönünü vermektir.

![Kurtarma sonrası](docs/img/konum_kurtarma.png)

### TF ağacı

```bash
ros2 run rqt_tf_tree rqt_tf_tree      # birkaç saniye sonra yenile düğmesine basın
```

> Simülasyonu `Ctrl+C` ile kapatın. Eskisi arkada kalırsa yenisi düzgün başlamaz; bu durumda Mac/Linux/Windows
> terminalinde `docker restart evliya-ros` çalıştırın.

Ayrıntılar ve test sonuçları: [docs/rapor/konum_bulma.md](docs/rapor/konum_bulma.md)

> Navigasyon adımı eklenecektir.
