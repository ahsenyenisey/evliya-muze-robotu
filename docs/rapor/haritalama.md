# Haritalama (SLAM)

**Hazırlayan:** Ahsen Yenisey (1306230123)

## 1. Amaç

EVLİYA gece müzede devriye gezerken nerede olduğunu bilmek için bir haritaya ihtiyaç duyuyor. Bu adımda robot müzeyi ilk kez dolaşıyor ve LiDAR taramalarından müzenin haritasını çıkarıyor. Kaydedilen harita sonraki adımlarda konum bulma (AMCL) ve navigasyon (Nav2) için kullanılıyor.

Çalıştırma:

```bash
ros2 launch evliya_navigation mapping.launch.py
# ikinci terminalde robotu sürmek için:
ros2 run teleop_twist_keyboard teleop_twist_keyboard
# harita tamamlanınca kaydetmek için:
ros2 run nav2_map_server map_saver_cli -f ros2_ws/src/evliya_navigation/maps/muze_haritasi
```

## 2. Paket seçimi

**slam_toolbox** (online async modu) kullandık.

| Seçenek | Değerlendirme |
|---|---|
| **slam_toolbox** (seçildi) | Nav2 ile aynı ekibin paketi, ROS 2 Lyrical'da hazır kurulu, döngü kapatma (loop closure) var, haritayı RViz'de canlı büyütüyor |
| Cartographer | Lyrical için paket olarak yayınlanmamış, kaynaktan derlemek gerekiyordu |
| GMapping | ROS 1 dönemi paketi, ROS 2 için resmî sürümü yok |

**Online async** modunda slam_toolbox robot hareket ederken haritayı günceller. İşlemci yetişemezse bazı taramaları atlar ama simülasyonu yavaşlatmaz. Bilgisayarımızda Gazebo yazılımsal çizim yaptığı için bu mod daha uygundu.

## 3. Robot ve dünya

Ayrıntılar `docs/tasarim.md` dosyasında. Haritalamayı ilgilendiren kısımlar:

- **Robot:** Yuvarlak gövdeli (yarıçap 21 cm), iki tekerlekli diferansiyel sürüşlü. LiDAR yerden 0,44 m yükseklikte. 360 ışın, 0,12–12 m menzil, 10 Hz.
- **Müze:** Yaklaşık 20 m × 14 m. Giriş holü, koridor ve üç sergi salonu var. Salonlar Osmanlı eserleri, Evliya Çelebi ve Anadolu arkeolojisi temalı.
- **Eserlerin yüksekliği:** LiDAR yalnızca tek bir yükseklikte tarama yaptığı için her eserin LiDAR yüksekliğine (0,44 m) ulaşan katı bir kaidesi var. Aksi halde robot eseri göremez ve haritada boşluk kalırdı.
- **Harita orijini:** Robot haritalamaya şarj istasyonunun önünden, dünyada (1,2; 2,0) noktasından başlıyor. Bu yüzden harita koordinatı = dünya koordinatı − (1,2; 2,0).

![Müze dünyası](../img/muze_genel.png)

## 4. Değiştirdiğimiz ayarlar

Taban olarak slam_toolbox'ın kendi `mapper_params_online_async.yaml` dosyasını aldık. Ayarlar `config/slam_toolbox.yaml` içinde, değişen satırlar `# DEĞİŞTİ` ile işaretli.

| Ayar | Varsayılan | Bizde | Neden |
|---|---|---|---|
| `use_sim_time` | – | `true` | Bütün düğümler Gazebo saatini kullanmalı (ödev şartı) |
| `base_frame` | `base_footprint` | `base_link` | EVLİYA'da `base_footprint` yok |
| `map_update_interval` | 5 s | 2 s | Harita RViz'de daha akıcı büyüsün |
| `min_laser_range` | 0 m | 0,12 m | LiDAR'ın en kısa menzili |
| `max_laser_range` | 20 m | 12 m | LiDAR'ın gerçek menzili |
| `transform_timeout` | 0,2 s | 0,5 s | Yazılımsal çizimde TF mesajları gecikebiliyor |
| `minimum_travel_distance` | 0,5 m | 0,3 m | Dar salonlarda daha sık tarama eklensin |
| `minimum_travel_heading` | 0,5 rad | 0,3 rad | Robot yerinde dönerken de harita güncellensin |

`resolution` 0,05 m'de bırakıldı. 5 cm'lik karelerle 1,2 m'lik bir kapı 24 kare genişliğinde oluyor ve kapılar haritada rahatça seçilebiliyor. Döngü kapatma da açık bırakıldı.

## 5. Haritalama süreci

Robot, bütün salonları, kapıları, koridoru ve holü dolaşan bir rota üzerinde yavaş hızla sürüldü. Rota eserlerin ve duvarların çevresinden geçti. Sonunda robot başladığı noktaya geri döndü, böylece döngü kapatma da devreye girebildi.

![Haritalama sırasında](../img/haritalama_sirasinda.png)

*Haritalama sırasında: harita robot ilerledikçe büyüyor. Kırmızı noktalar LiDAR taraması.*

Doğruluğu kontrol etmek için rotadaki 28 ara noktanın her birinde robotun odometriden bildiği konumu Gazebo'daki gerçek konumuyla karşılaştırdık. Fark hiçbir noktada **2 cm**'yi geçmedi.

![Haritalama sonu](../img/haritalama_sonu.png)

*Tur tamamlandığında RViz.*

## 6. Sonuç: kayıtlı harita

![Kayıtlı harita](../img/kayitli_harita.png)

| Özellik | Değer |
|---|---|
| Dosyalar | `maps/muze_haritasi.pgm` + `maps/muze_haritasi.yaml` |
| Boyut | 398 × 277 kare ≈ 19,9 m × 13,9 m |
| Çözünürlük | 0,05 m / kare |
| Mod | trinary (dolu / boş / bilinmiyor) |

Haritada duvarlar düz ve birbirine dik. Kapı boşlukları açık ve eserler salonlardaki yerlerinde görünüyor. Navigasyon için seçilen üç salon hedefinin ve şarj noktasının çevresinin 35 cm'lik bir alan içinde boş olduğunu kontrol ettik.

## 7. Karşılaşılan sorunlar ve çözümleri

| Sorun | Neden | Çözüm |
|---|---|---|
| Gazebo açılışta takılıyor, robot dünyaya eklenmiyordu | Gazebo sunucusu ile pencere tek komutla açılınca sunucu pencereyi bekliyor, robotu ekleyen komut ise sunucuyu bekliyordu | `robot.launch.py`'de sunucu (`-s`) ve pencere (`-g`) ayrı ayrı başlatıldı. Pencere `gazebo_arayuz:=false` ile tamamen kapatılabiliyor |
| Harita RViz'de "evrenin dışına" kaymış, duvarlar üst üste binmiş görünüyordu | Robot yerinde dönerken tekerlekler kayıyordu. Odometri robotun gerçekte döndüğünden 10–40° farklı bir açı hesaplıyordu | Üç düzeltme yapıldı: (1) DiffDrive'a açısal ivme sınırı (±1,5 rad/s²) eklendi, robot ani dönmüyor. (2) Sarhoş tekerlekler (caster) 2 mm yükseltildi, ana tekerlekler yere tam basıyor. (3) Tekerleklerin çarpışma şekli silindir yerine küre yapıldı, yerle temas tek noktada. Üç dönüş ve üç düz gidişten sonra odometri ile gerçek konum arasındaki fark birkaç milimetreye indi |
| Tekerlek kayması düzeldikten sonra harita Salon 3'te yine bozuldu | Tur rotası Göbeklitepe dikilitaşının kaidesine sürtüyordu. Robot takılınca tekerlekler boşa döndü ve odometri yaklaşık 0,5 m kaydı. Bu hata sonraki duvar çarpmalarına yol açtı | Sorun, her ara noktada gerçek konumu da kaydeden bir testle bulundu. Rota eserlerden uzak geçecek şekilde yeniden çizildi. Yeni turda hata 2 cm'nin altında kaldı |
| RViz'de robotun bütün parçaları aynı renkte görünüyordu | RViz bir parçadaki bütün şekilleri ilk malzemenin rengiyle çiziyor | Farklı renkteki her süs (pirinç şerit, kavuk, fener vb.) ayrı bir sabit parçaya (fixed link) taşındı |
| Yeni dünya dosyası bulunamadı | `--symlink-install` mevcut dosyaları bağlar ama yeni eklenen dosyaları kurmaz | Yeni dosya eklendikten sonra `colcon build` yeniden çalıştırıldı |
| RViz'de harita ızgaranın köşesinde kalıyor ve görünüm döndü | Izgara orijinde ortalanıyor, müze ise orijinin sağ üstünde. Görünüm açısı fareyle yanlışlıkla değişmişti | `haritalama.rviz`'de ızgara müzenin ortasına kaydırıldı, görünüm yukarıdan sabit açıyla ayarlandı |
| RViz terminalinde `indexed_8bit_image` GLSL hatası | Yazılımsal çizimde bir gölgelendirici derlenemiyor | Zararsız, harita yine çiziliyor. Görmezden gelindi |

**Önemli uyarı:** Haritalama sırasında robot Gazebo penceresinde fareyle sürüklenmemeli. Sürükleme odometriye yansımaz ve harita bozulur.

## 8. Sınırlılıklar

- **Tek yükseklikte tarama:** LiDAR yalnızca 0,44 m yüksekliği görüyor. Bu yüksekliğin altında veya üstünde kalan cisimler haritada yok. Bu yüzden müzedeki bütün eserlere bu yüksekliğe ulaşan kaideler koyduk.
- **Haritalama süresi:** Gazebo yazılımsal çizim yaptığı için simülasyon gerçek zamanın yaklaşık 0,6–1,0 katı hızında çalıştı. Robotu yavaş sürmek gerekti.
- **Odometriye bağımlılık:** slam_toolbox taramaları eşleştirirken odometriden başlıyor. Robot bir yere sürtüp tekerlekleri boşa dönerse harita bozulabiliyor. Bu yüzden rotayı eserlerden uzak tuttuk.
- **Sabit dünya varsayımı:** Harita kaydedildiği anki müzeyi gösteriyor. Sonradan eklenen bir engel (örneğin navigasyon testindeki nakliye sandığı) haritada yok. Bu engeller Nav2'nin yerel haritasında LiDAR ile algılanıyor.

## 9. Katkı (Ahsen Yenisey)

- Docker ortamı (ROS 2 Lyrical + Gazebo Jetty + Nav2 + slam_toolbox), başlatma ve durdurma betikleri
- Robot tasarım kararları ve gerekçeleri (`docs/tasarim.md`)
- EVLİYA robot modeli: yuvarlak gövde, tekerlekler, LiDAR, DiffDrive (`evliya_description` paketi)
- Gazebo–ROS köprüsü ayarları ve `robot.launch.py`
- Müze dünyası: üç sergi salonu, koridor, giriş holü ve dünyayı üreten betik (`muze_olustur.py`)
- Haritalama: `slam_toolbox.yaml`, `mapping.launch.py`, `haritalama.rviz` ve kayıtlı müze haritası
- Tekerlek kayması ve Gazebo açılış sorunlarının çözümü
- Ekip için kurulum ve iş bölümü kılavuzu
- README'nin haritalama bölümü
