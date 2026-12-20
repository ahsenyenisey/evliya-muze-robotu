# Konum Bulma (AMCL)

**Hazırlayan:** İsa Şebib (1306220177)

## 1. Amaç

Haritalama adımında müzenin haritası çıkarılıp kaydedildi. Bu adımda sistem **SLAM olmadan**, kayıtlı haritayla yeniden başlatılıyor ve robot haritanın neresinde olduğunu kendisi buluyor. Navigasyon bu tahminin üzerine kuruluyor: konumunu yanlış bilen robot, hedefe de yanlış yoldan gider.

Çalıştırma:

```bash
ros2 launch evliya_navigation lokalizasyon.launch.py
```

## 2. Paket seçimi

**AMCL** (Adaptive Monte Carlo Localization, `nav2_amcl`) kullandık.

AMCL, robotun olabileceği yerleri çok sayıda **parçacıkla** temsil ediyor. Robot hareket edince parçacıkları odometriye göre kaydırıyor. Sonra her parçacık için "robot burada olsaydı LiDAR ne görürdü?" diye bakıp gerçek taramayla karşılaştırıyor. Uymayan parçacıklar eleniyor, uyanlar çoğalıyor ve bulut robotun gerçek yerinde toplanıyor.

| Seçenek | Değerlendirme |
|---|---|
| **AMCL** (seçildi) | Parçacık bulutunu RViz'de doğrudan gösteriyor, Nav2'nin parçası, RViz'den başlangıç konumu verilebiliyor |
| slam_toolbox konum bulma modu | Parçacık bulutu göstermiyor; tahminin nasıl toparlandığını göstermek zorlaşıyor |

## 3. Sistemdeki yeri

![Sistem şeması](../img/sistem_semasi.png)

*Düğümler, topic'ler ve TF. Şema sade kalsın diye bütün düğümlerin dinlediği `/clock` çizgileri çizilmedi.*

- `map_server` kayıtlı haritayı `/map` olarak yayınlıyor.
- `amcl` haritayı, `/scan` taramasını ve odometri dönüşümünü kullanıp `map → odom` dönüşümünü yayınlıyor. Haritalamada bu dönüşümü slam_toolbox yayınlıyordu.
- `lifecycle_manager_localization` iki düğümü sırayla hazırlayıp çalıştırıyor: önce harita, sonra AMCL.

![TF ağacı](../img/tf_agaci.png)

*`rqt_tf_tree` çıktısı. Zincir tam: `map → odom → base_link → lidar_link`.*

## 4. Değiştirdiğimiz ayarlar

Taban olarak Nav2'nin Lyrical sürümündeki `nav2_params.yaml` dosyasını aldık. Ayarlar `config/amcl.yaml` içinde, değişen satırlar `# DEĞİŞTİ` ile işaretli.

| Ayar | Varsayılan | Bizde | Neden |
|---|---|---|---|
| `use_sim_time` | – | `true` | Bütün düğümler Gazebo saatini kullanmalı (ödev şartı) |
| `base_frame_id` | `base_footprint` | `base_link` | EVLİYA'da `base_footprint` yok |
| `set_initial_pose` | `false` | `true` | Robot her gece şarj istasyonundan başlıyor, haritada (0, 0, 0) |
| `max_particles` | 2000 | 5000 | Parçacıklar tüm müzeye dağıtılınca doğru yere yeterince düşsün |
| `update_min_d` | 0,25 m | 0,15 m | Robot yavaş (en çok 0,3 m/s), bulut daha erken toparlansın |
| `update_min_a` | 0,2 rad | 0,15 rad | Yerinde dönerken daha sık güncellensin |
| `laser_min_range` | −1 | 0,12 m | LiDAR'ın en kısa menzili |
| `laser_max_range` | 100 m | 12 m | LiDAR'ın en uzun menzili |

## 5. Normal başlangıç

Robot şarj istasyonundan başlatılıp holden koridora kadar yaklaşık 7 m gezdirildi. AMCL'in tahminini robotun Gazebo'daki gerçek konumuyla karşılaştırdık. Yayılım, parçacıkların ortalama konumdan uzaklığının karekök ortalamasıdır.

| Nokta | Bulutun yayılımı | Parçacık sayısı | Konum hatası |
|---|---|---|---|
| Başlangıç | 0,61 m | 1968 | 5 cm |
| 1 m sonra | 0,36 m | 567 | 12,5 cm |
| Hol geçişinin önü | 0,22 m | 501 | 14 cm |
| Koridora girince | 0,22 m | 501 | 5,5 cm |
| Koridorda 3 m sonra | 0,29 m | 501 | 2 cm |

Bulut toparlandıkça AMCL parçacık sayısını da alt sınıra (500) doğru indiriyor.

![Başlangıçta yayılmış bulut](../img/konum_baslangic.png)

*Başlangıç: yeşil oklar robotun çevresine yayılmış.*

![Toparlanmış bulut](../img/konum_toparlandi.png)

*Robot koridora gelince bulut toparlanmış. Koridor yönünde biraz uzun kalması, uzun duvarların koridor boyunca aynı görünmesinden kaynaklanıyor.*

## 6. Yanlış başlangıç testi

**Senaryo:** Biri robotu gündüz Salon 2'ye taşımış, robot ise kendini Salon 1'de sanıyor. İki salon aynı boyutta, eserlerin dizilişi farklı.

```bash
ros2 launch evliya_navigation lokalizasyon.launch.py \
    x:=9.8 y:=8.0 baslangic_x:=2.1 baslangic_y:=6.0
```

`x, y` robotun dünyada gerçekten doğduğu yer, `baslangic_x, baslangic_y` ise AMCL'e söylenen harita koordinatı (harita = dünya − (1,2; 2,0)). Aradaki fark 6,5 m.

### 6.1 Kendiliğinden toparlanıyor mu? Hayır.

Robot salonda gezdirildi ve koridora çıkarıldı. Hata bütün yol boyunca 6,4–6,5 m'de kaldı.

![Yanlış başlangıç](../img/konum_yanlis_baslangic.png)

*Robot gerçekte Salon 2'de, ama kendini Salon 1'de sanıyor. Kırmızı LiDAR noktaları Salon 1'in eserlerine uymuyor ve robot haritada bir vitrinin kenarına binmiş görünüyor.*

**Neden?** AMCL yalnızca elindeki parçacıklar arasından seçim yapıyor. Başlangıçta bütün parçacıklar Salon 1'e yerleştirildiği için Salon 2'de seçilebilecek hiç parçacık yok.

### 6.2 Kurtarma yöntemleri

| Yöntem | Nasıl | Sonuç |
|---|---|---|
| **A. Parçacıkları dağıtmak** | `/reinitialize_global_localization` servisi, ardından robotu yerinde döndürüp gezdirmek | Hata 4–13 cm'ye indi |
| **B. Elle konum vermek** | RViz'de "2D Pose Estimate" ile yaklaşık doğru konum | Verdiğimiz konumun hatası 22 cm'ydi, robot gezince 8 cm'ye indi |
| Otomatik kurtarma ayarı | `recovery_alpha_slow: 0.001`, `recovery_alpha_fast: 0.1` | Toparlanmadı, kapalı bıraktık |

![Dağıtılmış parçacıklar](../img/konum_dagitildi.png)

*Yöntem A: parçacıklar bütün müzeye dağıtıldı.*

![Kurtarma sonrası](../img/konum_kurtarma.png)

*Robot dönüp gezdikten sonra doğru yerde. Salon 3'te elenmemiş birkaç yanlış tahmin kalmış.*

**Yalnızca dönmek her zaman yetmiyor.** Yöntem A'yı 5000 parçacıkla 8 kez denedik. Yedisinde yerinde dönmek yetti. Birinde robot kendini önce Salon 3'te sandı, salonda gezince doğru yeri buldu. Bu yüzden kurtarma adımımız "dön **ve gez**".

**Parçacık sayısının etkisi:** Aynı noktada, yalnızca yerinde döndürerek beşer deneme yaptık. 5000 parçacık 5/5, varsayılan 2000 parçacık 4/5 denemede doğru yeri buldu. Deneme sayısı az olduğu için bu kesin bir kanıt değil, ama seçimimizi destekliyor.

**Otomatik kurtarma neden işe yaramadı?** Bu ayar, LiDAR uyumu *eskisine göre* kötüleşince rastgele parçacık ekliyor. Bizim testte uyum baştan beri kötü olduğu için AMCL'in bir düşüş görmediğini düşünüyoruz.

## 7. Sınırlılıklar

- **Robot kaybolduğunu kendisi fark etmiyor.** Yanlış salondayken de bulut sıkışık ve "emin" görünüyor. Kurtarmayı bir insanın başlatması gerekiyor.
- **Benzer mekânlar:** Salonların eserleri farklı olduğu için robot doğru yeri bulabiliyor. İki salon birebir aynı olsaydı, robot salondan çıkmadan hangisinde olduğunu bilemezdi.
- **Az özellikli koridor:** Uzun ve düz duvarlar arasında robot, koridorun neresinde olduğundan daha az emin. Ölçümde yayılım koridorda 0,22 m'den 0,29 m'ye çıktı.
- **Tek yükseklikte tarama:** LiDAR yalnızca yerden yaklaşık 0,44 m'deki cisimleri görüyor. Daha alçak veya daha yüksek cisimler konum bulmaya katkı vermiyor.
- **Haritanın güncelliği:** Eserlerin yeri çok değişirse LiDAR verisi haritaya uymaz ve tahmin zayıflar.

## 8. Karşılaşılan sorunlar

| Sorun | Neden | Çözüm |
|---|---|---|
| Parçacık bulutu açılışta RViz'de görünmüyor | Robot hareket edene kadar RViz'e yeni bulut gelmiyor | "2D Pose Estimate" ile konumu yeniden vermek ya da robotu biraz sürmek |
| RViz ekranı bir kez dondu, AMCL çalışmaya devam etti | Bulunamadı | Yalnızca RViz'i kapatıp yeniden açmak |
| Simülasyon tam kapanmadan yenisi açılınca AMCL başlamadı | İki Gazebo aynı anda saat yayınlıyor, zaman geri atlıyor | Launch'ı `Ctrl+C` ile kapatmak, gerekirse `docker restart evliya-ros` |
| `rqt_tf_tree` ağacı eksik gösterdi | Araç açılır açılmaz az veri toplamış oluyor | Birkaç saniye bekleyip yenile düğmesine basmak |

## 9. Katkı (İsa Şebib)

- Konum bulma: `amcl.yaml`, `lokalizasyon.launch.py` ve `konum_bulma.rviz`
- AMCL tahmininin robotun Gazebo'daki gerçek konumuyla karşılaştırılması
- Yanlış başlangıç testi, kurtarma yöntemlerinin ve parçacık sayısının denenmesi
- TF ağacı ekran görüntüsü ve sistem şeması
- README'nin ve raporun konum bulma bölümleri
- Grup raporunun ve sunumun birleştirilmesi
