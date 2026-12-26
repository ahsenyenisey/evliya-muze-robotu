# EVLİYA – Müze Gece Devriyesi Robotu
### Tasarım Kararları ve Gerekçeleri

> Bu doküman raporun "Görev, Robot ve Ortam" bölümünün ham hâlidir. Her kararın yanında **neden** öyle yaptığımız yazıyor. Sunumda hocanın "neden?" sorularının cevapları burada.

---

## 1. Görev ve senaryo

**İsim:** EVLİYA, gezdiği her yeri adım adım not eden ünlü gezgin **Evliya Çelebi**'den geliyor. Robotumuz da müzeyi gezip haritasını çıkarıyor, sonra salon salon dolaşıyor. İsim, işin kendisini anlatıyor.

**Problem:** Müzeler kapandıktan sonra gece bekçisi bütün salonları tek tek dolaşıp kontrol eder: unutulan bir ziyaretçi, açık kalmış bir vitrin, devrilmiş bir eser var mı? Bu iş uzun, tekrarlayan ve geceleri yorucu. Ayrıca bekçinin aynı anda yalnızca tek bir yerde olabilmesi güvenlik açığı oluşturuyor.

**EVLİYA'nın görevi:** Müze kapandıktan sonra **kendi çıkardığı haritayı kullanarak** sergi salonlarını sırayla kontrol etmek ve yolda karşılaştığı, haritada olmayan engellerin (unutulmuş bir sandık gibi) **etrafından dolaşmak**.

**Ödevin üç adımı senaryonun neresine oturuyor?**

| Ödevin adımı | Müzedeki karşılığı |
|---|---|
| **1. Haritalama (SLAM)** | Robot müzeye ilk geldiğinde planı bilmiyor. Bir gece boyunca bekçi kumandayla onu gezdiriyor ve robot müzenin haritasını çıkarıyor. |
| **2. Konum bulma (AMCL)** | Her gece robot şarj istasyonundan uyanıyor ve "haritanın neresindeyim?" diye konumunu buluyor. |
| **Yanlış başlangıç testi** | Biri robotu gündüz kaldırıp başka bir salona taşımış olsun. Robot kendini hâlâ eski yerinde sanıyor. Müze salonları birbirine benzediği için bu gerçekten kafa karıştırıcı bir durum. Robot birkaç metre gezince farkı fark edip doğru konumuna dönüyor. |
| **3. Navigasyon (Nav2)** | Gece devriyesi: Salon 1 → Salon 2 → Salon 3. |
| **Haritada olmayan engel** | Restorasyon ekibinin gündüz koridorda unuttuğu bir **nakliye sandığı**. Harita bunu bilmiyor, robot onu anlık olarak görüp etrafından dolaşıyor. |

**Müze ortamını zor yapan şeyler (tasarımı yönlendiren de bunlar):**

| Ortamın özelliği | Tasarıma etkisi |
|---|---|
| Değerli, kırılgan eserler ve cam vitrinler | Düşük hız, eserlerin etrafında **geniş güvenlik payı** |
| Kapı geçişleri, eserlerin arasındaki dar boşluklar | **Yuvarlak gövde**, kendi ekseni etrafında **yerinde dönebilme** |
| Birbirine benzeyen salonlar | 360° görüş: robot konumunu bulmak için her yönü görebilmeli |
| Kaidelerin ve vitrinlerin farklı yükseklikleri | LiDAR'ın, ortamdaki her şeyin denk geldiği bir yükseklikte durması |
| Gece, ışıklar kapalı | Kameraya değil **LiDAR'a** güveniyoruz, çünkü LiDAR karanlıktan etkilenmez |

---

## 2. Gövde: Yuvarlak, çünkü navigasyonu sadeleştiriyor

```
        ÜSTTEN GÖRÜNÜM (ön taraf sağda →)

                 .-~~~~~~~-.
              .'     ○       '.       ○ = sarhoş teker (caster), önde ve arkada
             /                 \
            |  ▐█▌         ▐█▌  |     ▐█▌ = tahrikli tekerlek (sol / sağ)
            |       ◉ LiDAR     |  →  ◉ = LiDAR, tam merkezde ve en üstte
             \                 /
              '.     ○       .'
                 '-._____.-'
```

- **Gerekçe 1, Nav2 ayarı sadeleşiyor:** Köşeli bir robotta Nav2'ye robotun şeklini köşe köşe tarif etmek gerekir (footprint). Yuvarlak robotta **tek bir yarıçap** yazmak yetiyor (`robot_radius`). Ayar hatası riski azalıyor.
- **Gerekçe 2, yerinde dönerken hiçbir yere çarpmaz:** Tekerlekler gövdenin tam ortasındaki aks üzerinde duruyor. Robot yerinde dönerken gövdesi yine **aynı dairenin içinde** kalıyor, köşesi olmadığı için vitrine sürtecek bir yeri yok. Köşeli bir robot dönerken köşeleri dışarı doğru süpürür.
- **Gerekçe 3, iki caster:** Tahrik aksı tam ortada olduğu için robot öne ya da arkaya yatabilir. Önde ve arkada birer sarhoş teker koyarak dört temas noktasıyla dengeyi sağladık.
- **Tekerlekler gövdenin içinde:** Dışarı taşan bir teker, kaide köşesine ya da vitrin ayağına çarpabilir.
- **ROS/Gazebo karşılığı:** Gazebo'nun `DiffDrive` sistemi. `/cmd_vel` (`geometry_msgs/Twist`) komutunu alıyor, `/odom` (`nav_msgs/Odometry`) ve `odom → base_link` TF'sini yayınlıyor.

---

## 3. Ölçüler

| Parametre | Değer | Gerekçe |
|---|---|---|
| Gövde çapı | **0,42 m** | Müze kapılarından (yaklaşık 1,2 m) rahatça geçiyor. Eser kaidelerinin arasından geçecek kadar küçük. |
| Gövde yüksekliği | **0,30 m** | Alçak gövde, ağırlık merkezini aşağıda tutuyor. Devrilip bir esere çarpma riski azalıyor. |
| "Kavuk" başlık | Gövdenin üstünde **0,08 m** | Evliya Çelebi'nin kavuğundan esinlenen görünüm. Robotun kimliğini veriyor. |
| LiDAR yüksekliği (yerden) | **~0,45 m** | Robotun en üst noktası. Böylece LiDAR ışınları robotun **kendi gövdesine çarpmıyor**. Vizede bunu yaşadık: LOKMAN'da arka ışınlar gövdeye çarpıyordu. Haritada bu, robotun kendini engel sanması demek olurdu. |
| Tekerlek yarıçapı / genişliği | **0,05 m / 0,03 m** | Müze zemini düz. Küçük teker gövdeyi alçak tutuyor. |
| Tekerlek aralığı | **0,30 m** | Tekerlekler gövde dairesinin içinde kalıyor. |

**Renkler:** Gece mavisi (lacivert) gövde, pirinç rengi şerit ve kavuk. Hem Osmanlı dönemi eşyalarına göndermesi var, hem de müzede "eserlerden biri" gibi görünüp şık durmasını istedik.

---

## 4. Sensörler

Final ödevi robottan yalnızca şunları istiyor: **lazer tarama, odometri, hız komutu alma ve TF yayını.** Gereksiz sensör eklemiyoruz, çünkü her fazla sensör yazılımsal render yapan konteynerimizde simülasyonu yavaşlatır.

| Veri | Kaynak | Topic | Mesaj tipi | Neden |
|---|---|---|---|---|
| Lazer tarama | 2D LiDAR, **360°**, ~12 m menzil | `/scan` | `sensor_msgs/LaserScan` | Haritalama, konum bulma ve engel görmenin hepsi buna dayanıyor. 360° seçtik, çünkü benzer salonlarda konum bulmak için arkayı da görmek gerekiyor. |
| Odometri | DiffDrive (tekerlek dönüşleri) | `/odom` | `nav_msgs/Odometry` | Robotun "ne kadar gittim?" tahmini. SLAM ve AMCL bunu LiDAR'la birleştiriyor. |
| Hız komutu | Nav2 / klavye | `/cmd_vel` | `geometry_msgs/Twist` | Robotu süren komut. |
| Eklem durumu | Gazebo | `/joint_states` | `sensor_msgs/JointState` | Tekerleklerin RViz'de dönmesi için. |
| Simülasyon saati | Gazebo | `/clock` | `rosgraph_msgs/Clock` | Bütün düğümler `use_sim_time: true` ile bu saati kullanıyor. |

**LiDAR'ın sınırı (raporun "sınırlılıklar" bölümüne):** 2D LiDAR yalnızca **tek bir yükseklikte** (~0,45 m) tarama yapıyor. Bu yükseklikten daha alçak (yere düşmüş bir broşür) ya da daha yüksek (sarkan bir pano) cisimleri göremez. Bu yüzden müzedeki kaideleri, vitrinleri ve nakliye sandığını LiDAR'ın görebileceği yükseklikte tasarlıyoruz.

---

## 5. TF ağacı

```
map ──► odom ──► base_link ──► lidar_link
                     ├──► sol_teker / sag_teker
                     └──► on_caster / arka_caster
```

| Bağlantı | Yayınlayan | Ne anlatıyor |
|---|---|---|
| `map → odom` | slam_toolbox (haritalamada) / AMCL (navigasyonda) | Odometrinin zamanla biriken kaymasını düzelten fark |
| `odom → base_link` | Gazebo DiffDrive (köprü üzerinden) | Tekerleklerden hesaplanan konum |
| `base_link → lidar_link` ve tekerlekler | robot_state_publisher (URDF'ten) | Parçaların robot üzerindeki sabit yerleri |

---

## 6. Müze dünyası

```
   ┌──────────────┬───────────┬──────────────┐
   │              │           │              │
   │   SALON 1    │  SALON 2  │   SALON 3    │
   │  (Osmanlı)   │(Seyahat-  │ (Arkeoloji)  │
   │  □   □   □   │  name)    │   ▭     ▭    │
   │              │  □   □    │              │
   └────┐  ┌──────┴──┐  ┌─────┴───┐  ┌───────┘
        │  │ ANA KORİDOR  [📦]    │  │        📦 = sonradan konacak sandık
   ─────┘  └─────────┘  └─────────┘  └───────
   │                                         │
   │   GİRİŞ HOLÜ   ▬ bilet bankosu    ⚡ şarj│   ⚡ = başlangıç noktası
   └─────────────────────────────────────────┘
```

- **Toplam alan yaklaşık 20 m × 14 m.** Ödev "boş dünya veya tek oda yetmez" diyor, biz duvarlarla ayrılmış **3 salon, 1 koridor ve 1 hol** yapıyoruz.
- **Salon 1 ve Salon 2 bilerek birbirine benzer.** İkisi de benzer boyutta ve içlerinde benzer kaideler var. Yanlış başlangıç testinin ilginç olmasını sağlayan şey bu. Ama tamamen aynı değiller: kaidelerin dizilişi farklı, böylece robot biraz gezince farkı anlayabiliyor. İki salon birebir aynı olsaydı robot hangisinde olduğunu **hiçbir zaman** bilemezdi. Bunu da sınırlılık olarak rapora yazacağız.
- **Salon 3 farklı:** içinde uzun dikdörtgen lahitler var.
- **Kapılar 1,2 m genişliğinde:** 0,42 m'lik robot için iki yanda rahat bir pay kalıyor, ama Nav2'nin güvenlik payını iyi ayarlamazsak "sığmıyorum" diyebilir. Ayar bölümünde anlatacağımız somut bir örnek.
- **Nakliye sandığı** (yaklaşık 0,8 m × 0,6 m, 0,7 m yüksekliğinde): Harita kaydedildikten **sonra** ana koridora konuyor. 0,7 m yüksek olduğu için LiDAR'ın tarama yüksekliğine denk geliyor ve robot onu görebiliyor.

---

## 7. Paket seçimleri (Lyrical arm64 deposunda varlıkları doğrulandı)

| Adım | Seçilen paket | Neden bu | Alternatif ve neden seçmedik |
|---|---|---|---|
| Haritalama | **slam_toolbox** (online async mod) | ROS 2'nin resmi önerdiği SLAM paketi, Nav2 ile birlikte çalışacak şekilde yapılmış. Haritayı RViz'de canlı gösteriyor ve kaydetmeyi kolaylaştırıyor. | **Cartographer:** Lyrical için paketi yayınlanmamış. |
| Konum bulma | **AMCL** (Nav2'nin içinde) | Parçacık bulutunu RViz'de gösteriyor, ödevin istediği "tahminin nasıl toparlandığı" doğrudan görünüyor. Yanlış başlangıç konumu RViz'den "2D Pose Estimate" ile verilebiliyor. | slam_toolbox'ın konum bulma modu: parçacık bulutu göstermiyor, ödevin istediği görüntüyü vermiyor. |
| Global planlayıcı | **NavFn** (Nav2) | Klasik ve anlaşılır bir yol bulma yöntemi (Dijkstra/A*). Sunumda anlatması kolay. | Smac planlayıcı: yuvarlak, yerinde dönebilen bir robot için gereksiz karmaşık. |
| Yerel planlayıcı | **DWB** (Nav2) | Derste anlatılan "dinamik pencere" yaklaşımı. Olası hızları deneyip engele en uzak ve hedefe en yakın olanı seçiyor, yani **sandığın etrafından dolaşmayı** gerçekten bu yapıyor. Hafif olduğu için yazılımsal render yapan konteynerde rahat çalışıyor. | **MPPI:** Daha yeni ama işlemciyi çok kullanıyor. Regulated Pure Pursuit: yolu takip ediyor, ama engelin etrafından dolaşmak yerine çoğunlukla durup bekliyor. |

**Önemli ayarlar (rapor için şimdiden not):**

| Ayar | Değer (başlangıç) | Gerekçe |
|---|---|---|
| `robot_radius` | 0,21 m | Gövde çapının yarısı |
| `inflation_radius` | ~0,45 m | Eserlerin etrafında güvenlik payı. Değerli eserlere yaklaşmasın, ama kapıdan da geçebilsin. Bu dengeyi testlerle ayarlayacağız. |
| En yüksek ileri hız | 0,30 m/s | Gece ve kırılgan eserler: yavaş ve sakin |
| En yüksek dönüş hızı | 1,0 rad/s | Yerinde dönerken savrulmasın |
| `use_sim_time` | `true` (tüm düğümlerde) | Ödevin şartı; saat uyuşmazsa TF hataları çıkıyor |

---

## 8. Klasör yapısı

```
final/
├── docker/ , baslat.sh , ...            ← Docker ortamı ve başlatma betikleri
├── docs/                                ← tasarım, rapor, ekran görüntüleri
└── ros2_ws/src/
    ├── evliya_description/              ← robot modeli (URDF/Xacro) + RViz ayarı
    └── evliya_navigation/               ← BİZİM ana paketimiz
        ├── launch/robot.launch.py       ← ortak: dünya + robot + köprü + RViz
        ├── launch/mapping.launch.py     ← dünya + robot + SLAM + RViz
        ├── launch/lokalizasyon.launch.py← dünya + robot + harita + AMCL + RViz
        ├── launch/navigation.launch.py  ← dünya + robot + harita + AMCL + Nav2 + RViz
        ├── config/                      ← slam, amcl, nav2, köprü ayarları (.yaml)
        ├── maps/                        ← kaydedilen harita (.pgm + .yaml)
        ├── worlds/                      ← müze dünyası (.sdf)
        ├── models/                      ← haritada olmayan engel: nakliye sandığı
        ├── rviz/                        ← RViz ayarları
        └── scripts/                     ← muze_olustur.py (dünya üretici), devriye.py (3 salonu sırayla gezen düğüm)
```

---

## 9. Ekip iş bölümü

Ödev "herkes kendi işini kendi hesabından commit etsin" diyor. Bu yüzden işi ödevin üç adımına göre böldük:

| Üye | Sorumluluk | Commit edeceği dosyalar |
|---|---|---|
| **Ahsen Yenisey** (1306230123) | Ortam, robot modeli, müze dünyası, **haritalama** | `docker/`, `evliya_description/`, `worlds/`, `mapping.launch.py`, slam ayarı, `maps/` |
| **İsa Şebib** (1306220177) | **Konum bulma** (AMCL) ve yanlış başlangıç testi | `amcl.yaml`, `lokalizasyon.launch.py`, test ekran görüntüleri, TF ağacı, rapordaki konum bulma bölümü |
| **Hüseyin Atay** (1306230081) | **Navigasyon** (Nav2), 3 hedef ve sandık testi | `nav2.yaml`, `navigation.launch.py`, `devriye.py`, nakliye sandığı |
