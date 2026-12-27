## 1. Görev ve genel bakış

EVLİYA, müze kapandıktan sonra sergi salonlarını sırayla dolaşan bir gece devriyesi robotudur. Adını gezgin Evliya Çelebi'den alıyor. Ödevin üç adımı senaryoda şöyle yer alıyor:

| Adım | Müzedeki karşılığı | Paket | Hazırlayan |
|---|---|---|---|
| 1. Haritalama | Bekçi robotu bir kez gezdiriyor, robot haritayı çıkarıyor | `slam_toolbox` | Ahsen Yenisey |
| 2. Konum bulma | Robot her gece kayıtlı haritada yerini buluyor | `nav2_amcl` | İsa Şebib |
| 3. Navigasyon | Salon 1 → Salon 2 → Salon 3 → şarj istasyonu | Nav2 (NavFn + DWB) | Hüseyin Atay |

Bütün adımlar kendi paketimiz `evliya_navigation` içindeki launch dosyalarıyla başlıyor:

| Launch dosyası | Ne açıyor? |
|---|---|
| `mapping.launch.py` | Dünya + robot + SLAM + RViz |
| `lokalizasyon.launch.py` | Dünya + robot + kayıtlı harita + AMCL + RViz |
| `navigation.launch.py` | Dünya + robot + kayıtlı harita + AMCL + Nav2 + RViz |

Ortam: ROS 2 Lyrical ve Gazebo Jetty, Docker konteynerinde. Kurulum ve çalıştırma adımları depodaki README dosyasında.

## 2. Robot ve ortam

**Robot.** TurtleBot3 yerine kendi tasarımımız EVLİYA'yı kullandık. Gövdesi yuvarlak (yarıçap 0,21 m), iki tekerlekli diferansiyel sürüşlü. Yuvarlak gövde Nav2 ayarını sadeleştiriyor: köşe köşe bir footprint yerine tek bir yarıçap yetiyor ve robot yerinde dönerken hiçbir köşesi dışarı taşmıyor. En yüksek hızı 0,3 m/s ve 1,0 rad/s. LiDAR en üstte, yerden 0,44 m yükseklikte: 360 ışın, 0,12–12 m menzil, 10 Hz.

**Müze.** Yaklaşık 20 m × 14 m. Giriş holü, koridor ve üç sergi salonu var. Kapılar 1,2 m genişliğinde. LiDAR tek yükseklikte taradığı için her eserin 0,44 m'ye ulaşan katı bir kaidesi var.

![Müze dünyası: üç salon, koridor ve giriş holü (Gazebo)](../img/muze_salonlar.png){72}

**Topic'ler ve mesaj türleri**

| Veri | Topic | Mesaj türü | Yayınlayan |
|---|---|---|---|
| Lazer tarama | `/scan` | `sensor_msgs/msg/LaserScan` | Gazebo (köprü) |
| Odometri | `/odom` | `nav_msgs/msg/Odometry` | Gazebo DiffDrive (köprü) |
| Hız komutu | `/cmd_vel` | `geometry_msgs/msg/Twist` | Klavye ya da Nav2 |
| Dönüşümler | `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | Köprü, robot_state_publisher, AMCL / slam_toolbox |
| Eklem durumu | `/joint_states` | `sensor_msgs/msg/JointState` | Gazebo (köprü) |
| Simülasyon saati | `/clock` | `rosgraph_msgs/msg/Clock` | Gazebo (köprü) |
| Harita | `/map` | `nav_msgs/msg/OccupancyGrid` | slam_toolbox ya da map_server |
| Parçacık bulutu | `/particle_cloud` | `nav2_msgs/msg/ParticleCloud` | AMCL |
| Başlangıç konumu | `/initialpose` | `geometry_msgs/msg/PoseWithCovarianceStamped` | RViz |

## 3. Sistem şeması ve TF ağacı

Şema, navigasyon modundaki bütün düğümleri gösteriyor. Haritalama modunda konum bulma ve navigasyon kutularının yerinde `slam_toolbox` çalışıyor. Sade kalsın diye bütün düğümlerin dinlediği `/clock` çizgileri çizilmedi.

![Sistem şeması: düğümler, topic'ler ve TF çerçeveleri.](../img/sistem_semasi_rapor.png){yatay}

![TF ağacı (rqt_tf_tree çıktısı). Zincir tam: map → odom → base_link → lidar_link.](../img/tf_agaci.png){100}

| Bağlantı | Yayınlayan | Anlamı |
|---|---|---|
| `map → odom` | Haritalamada slam_toolbox, sonraki adımlarda AMCL | Odometrinin biriken hatasını düzelten fark |
| `odom → base_link` | Gazebo DiffDrive (köprü üzerinden) | Tekerleklerden hesaplanan konum |
| `base_link → lidar_link` ve diğer parçalar | robot_state_publisher | Parçaların robot üzerindeki yeri |

Bütün düğümler `use_sim_time: true` ile Gazebo saatini kullanıyor.

## 4. Haritalama

### 4.1 Paket seçimi

**slam_toolbox**'ı online async modunda kullandık. Lyrical'da hazır kurulu, döngü kapatma özelliği var ve haritayı RViz'de canlı büyütüyor. Bu modda işlemci yetişemezse bazı taramalar atlanıyor ama simülasyon yavaşlamıyor. Cartographer'ın Lyrical için hazır paketi yok, GMapping ise ROS 1 döneminden.

### 4.2 Değiştirdiğimiz ayarlar (`config/slam_toolbox.yaml`)

| Ayar | Varsayılan | Bizde | Neden |
|---|---|---|---|
| `base_frame` | `base_footprint` | `base_link` | EVLİYA'da `base_footprint` yok |
| `map_update_interval` | 5 s | 2 s | Harita RViz'de daha akıcı büyüsün |
| `min_laser_range` | 0 m | 0,12 m | LiDAR'ın en kısa menzili |
| `max_laser_range` | 20 m | 12 m | LiDAR'ın en uzun menzili |
| `transform_timeout` | 0,2 s | 0,5 s | Yazılımsal çizimde TF mesajları gecikebiliyor |
| `minimum_travel_distance` | 0,5 m | 0,3 m | Dar salonlarda daha sık tarama eklensin |
| `minimum_travel_heading` | 0,5 rad | 0,3 rad | Robot yerinde dönerken de harita güncellensin |

### 4.3 Sonuç

Robot salonları, kapıları, koridoru ve holü dolaşan bir rotada yavaşça sürüldü ve başladığı yere döndü. Rotadaki 28 ara noktada odometri konumu Gazebo'daki gerçek konumla karşılaştırıldı, fark hiçbir noktada 2 cm'yi geçmedi.

![Haritalama sırasında: harita robot ilerledikçe büyüyor. Kırmızı noktalar LiDAR taraması.](../img/haritalama_sirasinda.png){half}
![Haritalama sonu: tur tamamlandığında RViz.](../img/haritalama_sonu.png){half}

![Kayıtlı harita (muze_haritasi.pgm + .yaml): 398 × 277 kare, 5 cm çözünürlük, yaklaşık 19,9 m × 13,9 m.](../img/kayitli_harita.png){62}

Robot haritalamaya dünyada (1,2; 2,0) noktasından başladığı için **harita koordinatı = dünya koordinatı − (1,2; 2,0)**.

## 5. Konum bulma

### 5.1 Paket seçimi

**AMCL** kullandık. AMCL robotun olabileceği yerleri çok sayıda parçacıkla temsil ediyor. Robot hareket edince parçacıkları odometriye göre kaydırıyor, sonra gerçek LiDAR taramasını her parçacığın görmesi gerekenle karşılaştırıyor. Uymayanlar eleniyor, uyanlar çoğalıyor. slam_toolbox'ın konum bulma modu parçacık bulutu göstermediği için onu seçmedik.

### 5.2 Değiştirdiğimiz ayarlar (`config/amcl.yaml`)

| Ayar | Varsayılan | Bizde | Neden |
|---|---|---|---|
| `base_frame_id` | `base_footprint` | `base_link` | EVLİYA'da `base_footprint` yok |
| `set_initial_pose` | `false` | `true` | Robot her gece şarj istasyonundan başlıyor, haritada (0, 0, 0) |
| `max_particles` | 2000 | 5000 | Parçacıklar tüm müzeye dağıtılınca doğru yere yeterince düşsün |
| `update_min_d` | 0,25 m | 0,15 m | Robot yavaş, bulut daha erken toparlansın |
| `update_min_a` | 0,2 rad | 0,15 rad | Yerinde dönerken daha sık güncellensin |
| `laser_min_range` | −1 | 0,12 m | LiDAR'ın en kısa menzili |
| `laser_max_range` | 100 m | 12 m | LiDAR'ın en uzun menzili |

### 5.3 Normal başlangıç

SLAM kapalıyken robot şarj istasyonundan koridora kadar yaklaşık 7 m sürüldü. Yayılım, parçacıkların ortalama konumdan uzaklığının karekök ortalamasıdır. Hata, tahminin Gazebo'daki gerçek konuma uzaklığıdır.

| Nokta | Bulutun yayılımı | Parçacık sayısı | Konum hatası |
|---|---|---|---|
| Başlangıç | 0,61 m | 1968 | 5 cm |
| 1 m sonra | 0,36 m | 567 | 12,5 cm |
| Hol geçişinin önü | 0,22 m | 501 | 14 cm |
| Koridora girince | 0,22 m | 501 | 5,5 cm |
| Koridorda 3 m sonra | 0,29 m | 501 | 2 cm |

![Başlangıç: yeşil oklar (parçacıklar) robotun çevresine yayılmış.](../img/konum_baslangic.png){half}
![Robot koridora gelince bulut toparlanmış.](../img/konum_toparlandi.png){half}

### 5.4 Yanlış başlangıç testi

**Senaryo:** Biri robotu gündüz Salon 2'ye taşımış, robot ise kendini Salon 1'de sanıyor. Gerçek yer ile AMCL'e söylenen yer arasında 6,5 m var.

```
ros2 launch evliya_navigation lokalizasyon.launch.py \
    x:=9.8 y:=8.0 baslangic_x:=2.1 baslangic_y:=6.0
```

**Kendiliğinden toparlanmıyor.** Robot salonda ve koridorda gezdirildi, hata 6,4–6,5 m'de kaldı. AMCL yalnızca elindeki parçacıklar arasından seçim yapabiliyor. Hepsi Salon 1'de olduğu için Salon 2'de seçilebilecek parçacık yok.

![Yanlış başlangıç: robot gerçekte Salon 2'de, haritada Salon 1'de. Kırmızı LiDAR noktaları eserlere uymuyor.](../img/konum_yanlis_baslangic.png){62}

| Kurtarma yöntemi | Nasıl | Sonuç |
|---|---|---|
| **A. Parçacıkları dağıtmak** | `/reinitialize_global_localization` servisi, sonra robotu döndürüp gezdirmek | Hata 4–13 cm'ye indi |
| **B. Elle konum vermek** | RViz'de "2D Pose Estimate" | Verilen konumun hatası 22 cm'ydi, robot gezince 8 cm'ye indi |
| Otomatik kurtarma ayarı | `recovery_alpha_slow: 0.001`, `recovery_alpha_fast: 0.1` | Toparlanmadı, kapalı bıraktık |

![Yöntem A: parçacıklar bütün müzeye dağıtıldı.](../img/konum_dagitildi.png){half}
![Robot dönüp gezdikten sonra doğru yerde.](../img/konum_kurtarma.png){half}

Yöntem A 8 kez denendi. Yedisinde yerinde dönmek yetti. Birinde robot kendini önce Salon 3'te sandı, gezince doğru yeri buldu. Bu yüzden kurtarma adımımız "dön **ve gez**". Aynı noktada beşer denemede 5000 parçacık 5/5, varsayılan 2000 parçacık 4/5 doğru yeri buldu. Deneme sayısı az olduğu için bu kesin bir kanıt değil.

## 6. Navigasyon

### 6.1 Paket seçimi

| Görev | Seçim | Neden | Seçmediğimiz |
|---|---|---|---|
| Global plan | **NavFn** (Dijkstra) | Harita küçük, en kısa yolu hızlı buluyor | Smac: yerinde dönebilen yuvarlak robot için gereksiz karmaşık |
| Yerel plan | **DWB** | Olası hızları 1,5 s ileri simüle edip puanlıyor, engelin etrafından dolaşabiliyor | MPPI: işlemciyi çok kullanıyor. Regulated Pure Pursuit: engelde dolaşmak yerine durma eğiliminde |

`navigation.launch.py`, konum bulma launch dosyasını içine alıp üstüne Nav2 düğümlerini açıyor. Kullanmadığımız düğümleri (`route_server`, `docking_server`, `following_server`) hiç başlatmıyoruz. Hız komutu robota şu zincirle ulaşıyor: `controller_server` → `velocity_smoother` → `collision_monitor` → `/cmd_vel`.

### 6.2 Değiştirdiğimiz ayarlar (`config/nav2.yaml`)

| Ayar | Varsayılan | Bizde | Neden |
|---|---|---|---|
| Yerel planlayıcı | MPPI | DWB | Konteyner grafikleri işlemciyle çiziyor, daha hafif bir yöntem gerekiyordu |
| `robot_radius` | 0,22 m | 0,21 m | EVLİYA'nın gövde yarıçapı |
| `inflation_radius` | 0,70 m | 0,45 m | 1,2 m'lik kapının ortası duvarlara 0,6 m uzakta. 0,70'te kapının ortası bile "pahalı" kalıyordu |
| Yerel costmap katmanı | `voxel_layer` | `obstacle_layer` | Tek düzlemli LiDAR için 3B katman gereksiz |
| `obstacle_max_range` (global) | 2,5 m | 5 m | Haritada olmayan engel erken görülsün, global plan erken değişsin |
| `enable_stamped_cmd_vel` | `true` | `false` | Köprü düz `Twist` bekliyor, yoksa robot kıpırdamıyor |
| `max_vel_x`, `max_vel_theta` | – | 0,3 m/s, 1,0 rad/s | Gazebo'daki DiffDrive sınırlarıyla aynı |
| `acc_lim_x`, `acc_lim_theta` | – | 0,5 m/s², 1,5 rad/s² | Aşılırsa tekerlek kayıyor ve odometri bozuluyor |
| `controller_frequency` | 20 Hz | 10 Hz | 0,3 m/s hızda yeterli, işlemciyi rahatlatıyor |
| `PathDist.scale` | 32 (DWB örneği) | 24 | Robot plana daha gevşek bağlansın, engelin etrafından dolaşabilsin |
| `BaseObstacle.scale` | 0,02 (DWB örneği) | 0,05 | Eserlerin yakınından geçmek daha pahalı olsun |
| `xy_goal_tolerance` | 0,25 m | 0,20 m | Salon ortasında yeterli hassasiyet |
| `movement_time_allowance` | 10 s | 15 s | Yavaş robota erken "takıldı" denmesin |

### 6.3 Sırayla üç hedef

`devriye.py` düğümü hedefleri Nav2'ye sırayla gönderiyor. Bir hedefe ulaşılamazsa onu not edip sonrakine geçiyor.

```
ros2 launch evliya_navigation navigation.launch.py
ros2 run evliya_navigation devriye.py
```

| Hedef | Harita koordinatı (x; y) | Sonuç |
|---|---|---|
| Salon 1 | (0,0; 6,3) | Ulaşıldı |
| Salon 2 | (10,1; 9,5) | Ulaşıldı |
| Salon 3 | (15,3; 6,8) | Ulaşıldı |
| Şarj istasyonu | (0,0; 0,0) | Dönüldü |

![1. hedef: robot Salon 1'de. Mavi çizgi Salon 2'ye giden global plan.](../img/nav_hedef1.png){half}
![2. hedef: robot Salon 2'de. Plan Salon 3'e kapıdan geçiyor.](../img/nav_hedef2.png){half}

![3. hedef: robot Salon 3'te. Plan şarj istasyonuna dönüyor.](../img/nav_hedef3.png){half}
![Devriye düğümünün çıktısı: 4/4 hedef başarılı.](../img/nav_devriye_sonuc.png){half}

### 6.4 Planlar ve costmap'ler

![Koridorda global plan (mavi), global costmap (bütün harita) ve yerel costmap (robotun çevresindeki koyu 3 × 3 m kare).](../img/nav_costmaplar.png){66}

- **Global costmap:** Kayıtlı harita, LiDAR'ın gördüğü engeller ve şişirme katmanı. Bütün müzeyi kapsıyor.
- **Yerel costmap:** Robotla birlikte kayan 3 × 3 m'lik pencere. Yalnızca LiDAR'ın gördüklerinden oluşuyor.

### 6.5 Haritada olmayan engel

Harita kaydedildikten sonra koridora 60 × 40 × 50 cm'lik bir **nakliye sandığı** eklendi. Sandık kayıtlı haritada yok, robot onu yalnızca LiDAR ile görüyor.

```
ros2 launch evliya_navigation navigation.launch.py \
    sandik:=true sandik_x:=10.2 sandik_y:=5.5
ros2 run evliya_navigation devriye.py
```

Sandık, robotun Salon 3'ten şarj istasyonuna dönerken kullandığı yolun üstünde. Aynı devriye sandıksız ve sandıklı yapıldı:

| | Sandıksız | Sandıklı |
|---|---|---|
| Robotun sandık hizasındaki yeri (harita, y) | 3,8 m | 2,8 m |
| Gövdenin sandığa en yakın mesafesi | – | 27 cm |
| Ulaşılan hedef | 4/4 | 4/4 |
| Kurtarma davranışı | 0 | 0 |

Robot sandığı görünce yolunu yaklaşık 1 m kaydırdı ve durmadan etrafından geçti. İki planlayıcı birlikte çalışıyor: LiDAR sandığı her iki costmap'e de işliyor, NavFn global planı sandığın etrafından yeniden çiziyor, DWB de yerel costmap'e bakarak çarpmayan hız komutunu seçiyor.

![Yakın çekim: sandığın LiDAR'a görünen iki yüzü costmap'te "L" biçiminde. Mavi çizgi global plan, robotun önündeki sarı çizgi DWB'nin yerel planı. Koyu kare yerel costmap.](../img/nav_kacinma_yakin.png){74}

![Sandık görüldü, plan altından geçiyor.](../img/nav_sandik_koridor1.png){half}
![Robot sandığın yanından geçiyor.](../img/nav_sandik_koridor2.png){half}

**Dar geçitte takılma.** Sandık hol geçişinin hemen önüne, dünyada (3,9; 5,0) noktasına konunca sonuç değişken oldu. Bir çalıştırmada robot sandığın yanından ilerledi, sonraki dört denemede ise geçişin önünde sağa sola dönerek kaldı. Nav2 bunların üçünde "Failed to make progress" hatası verdi. Global plan sabitti, robotu ilerletemeyen DWB'ydi. Engel ağırlığını düşürmek, şişirme yarıçapını büyütmek ve hedef ağırlıklarını azaltmak tek başına çözmedi. Bunu bir sınırlılık olarak bırakıyoruz.

## 7. Karşılaşılan sorunlar ve çözümleri

| Adım | Sorun | Neden | Çözüm |
|---|---|---|---|
| Ortam | Gazebo açılışta takılıyor, robot dünyaya eklenmiyordu | Sunucu pencereyi, robotu ekleyen komut da sunucuyu bekliyordu | `robot.launch.py` içinde sunucu ve pencere ayrı ayrı başlatıldı |
| Haritalama | Haritadaki duvarlar üst üste biniyordu | Robot dönerken tekerlekler kayıyor, odometri 10–40° yanlış hesaplıyordu | Açısal ivme sınırı (1,5 rad/s²) eklendi, caster'lar 2 mm yükseltildi, tekerleklerin çarpışma şekli küre yapıldı |
| Haritalama | Harita Salon 3'te yine bozuldu | Robot bir kaideye sürtüyor, tekerlekler boşa dönüyordu | Rota eserlerden uzak geçecek şekilde yeniden çizildi |
| Konum bulma | Parçacık bulutu açılışta RViz'de görünmüyordu | Robot hareket edene kadar RViz'e yeni bulut gelmiyor | Robotu biraz sürmek ya da "2D Pose Estimate" vermek |
| Konum bulma | Yeni simülasyon açılınca AMCL başlamadı | Eski simülasyon tam kapanmamıştı, iki Gazebo aynı anda saat yayınlıyordu | Launch'ı `Ctrl+C` ile kapatmak, gerekirse konteyneri yeniden başlatmak |
| Navigasyon | Hız komutu mesaj türleri uyuşmuyordu | Lyrical'da Nav2 varsayılan olarak `TwistStamped` yayınlıyor, köprümüz `Twist` bekliyor | `enable_stamped_cmd_vel: false` |
| Navigasyon | Nav2'nin hazır launch dosyası ihtiyacımıza uymuyordu | Kullanmadığımız düğümleri de açıyor, ayarı eksik tek bir düğüm Nav2'nin açılmasını durduruyor | Yalnızca gereken 8 düğüm kendi launch dosyamızda başlatıldı |
| Navigasyon | `navigation.launch.py` ile açınca AMCL verilen başlangıç konumunu almıyor, (0, 0, 0)'da başlıyordu | Konum hem `amcl.yaml` içinde hem launch argümanında yazılıydı, yaml'daki sıfırlar kazanıyordu | Konum `amcl.yaml`'dan kaldırıldı, tek kaynak launch argümanı oldu |

## 8. Sınırlılıklar

- **Tek yükseklikte tarama:** LiDAR yalnızca 0,44 m'yi görüyor. Daha alçak ya da daha yüksek cisimler haritada da engel algılamada da yok.
- **Robot kaybolduğunu fark etmiyor:** Yanlış salondayken de parçacık bulutu sıkışık görünüyor. Kurtarmayı bir insanın başlatması gerekiyor.
- **Benzer mekânlar:** İki salon birebir aynı olsaydı, robot salondan çıkmadan hangisinde olduğunu bilemezdi.
- **Az özellikli koridor:** Uzun düz duvarlar arasında robot koridorun neresinde olduğundan daha az emin. Yayılım 0,22 m'den 0,29 m'ye çıktı.
- **Duvar ucuna yakın engeller:** Engel dar bir geçidin hemen önündeyse yerel planlayıcı takılabiliyor (bölüm 6.5). Devriye düğümü 240 s sonra o hedefi bırakıp sonrakine geçiyor.
- **Salon 2 → Salon 3 geçişi:** Sandık olmadan da bazı devriyelerde robot Salon 2'den çıkarken yerel planlayıcı ilerleyemedi ("Failed to make progress") ve devriye 3/4 hedefle bitti. Aynı hedef tek başına gönderildiğinde ve diğer devriyelerde Salon 3'e ulaşıldı. Devriye düğümü bu durumda Salon 3'ü "kontrol edilemedi" diye not edip şarj istasyonuna dönüyor.
- **Odometriye bağımlılık:** Robot bir yere sürtüp tekerlekleri boşa dönerse hem harita hem konum tahmini bozulabiliyor.
- **Yalnızca simülasyon:** Sistem gerçek bir robotta denenmedi.

## 9. Katkı tablosu

| Üye | Yaptıkları |
|---|---|
| **Ahsen Yenisey** (1306230123) | Docker ortamı ve başlatma betikleri; robot tasarımı ve modeli (`evliya_description`); Gazebo–ROS köprüsü ve `robot.launch.py`; müze dünyası; haritalama (`slam_toolbox.yaml`, `mapping.launch.py`, kayıtlı harita); tekerlek kayması ve Gazebo açılış sorunlarının çözümü |
| **İsa Şebib** (1306220177) | Konum bulma (`amcl.yaml`, `lokalizasyon.launch.py`, `konum_bulma.rviz`); AMCL tahmininin gerçek konumla karşılaştırılması; yanlış başlangıç testi ve kurtarma denemeleri; TF ağacı ve sistem şeması; birleşik sistemin sandıklı ve sandıksız denenmesi; README'nin konum bulma bölümü; raporun birleştirilmesi |
| **Hüseyin Atay** (1306230081) | Navigasyon (`nav2.yaml`, `navigation.launch.py`, `navigasyon.rviz`); üç salonu sırayla gezen `devriye.py`; nakliye sandığı modeli ve engel testi; sistem şemasının Nav2 bölümü; navigasyon ekran görüntüleri |

