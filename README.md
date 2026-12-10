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

> Kurulum ve çalıştırma adımları proje ilerledikçe ayrıntılandırılacaktır.
