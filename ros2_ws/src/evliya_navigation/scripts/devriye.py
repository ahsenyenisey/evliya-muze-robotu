#!/usr/bin/env python3
"""
EVLİYA – GECE DEVRİYESİ düğümü (ödevin 3. adımı: en az 3 hedefe sırayla gitme).

Robot şarj istasyonundan çıkar, Salon 1 → Salon 2 → Salon 3 sırasıyla gezer
ve şarj istasyonuna geri döner.

Çalıştırma (navigation.launch.py açıkken, ikinci terminalde):
  ros2 run evliya_navigation devriye.py

Nasıl çalışır?
  nav2_simple_commander'ın BasicNavigator sınıfı, RViz'deki "Nav2 Goal" düğmesinin
  yaptığı işi koddan yapar: bt_navigator'ın navigate_to_pose eylemine hedef gönderir,
  robot giderken geri bildirim (kalan mesafe) okur, sonunda sonucu (başarılı / iptal /
  başarısız) alır.

Hedefler HARİTA koordinatında (harita = dünya - (1.2, 2.0)). Her birinin çevresindeki
60 cm'nin kayıtlı haritada boş olduğu kontrol edildi.

Bir salona ulaşılamazsa ne olur?
  Nav2 önce kendi kurtarma davranışlarını dener (costmap temizle, dön, geri git, bekle).
  Yine olmazsa ya da süre dolarsa bu düğüm o salonu "kontrol edilemedi" diye not eder
  ve devriyeyi bir sonraki salonla sürdürür. Gerçek bir devriyede tek bir kapalı kapı
  yüzünden bütün tur iptal edilmemeli. Sonda hangi salonların kontrol edildiği yazılır.
"""
import math

import rclpy
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from rclpy.duration import Duration
from rclpy.parameter import Parameter

# (ad, x, y, yaw)  — HARİTA koordinatı, yaw radyan (0 = +x yönü, π/2 = +y yönü)
HEDEFLER = [
    ('Salon 1', 0.0, 6.3, math.pi / 2),       # dünya (1.2, 8.3)
    ('Salon 2', 10.1, 9.5, 0.0),              # dünya (11.3, 11.5)
    ('Salon 3', 15.3, 6.8, -math.pi / 2),     # dünya (16.5, 8.8)
    ('Şarj istasyonu', 0.0, 0.0, 0.0),        # dünya (1.2, 2.0)
]

# Bir hedef için en fazla bekleme süresi (simülasyon saati). En uzak yol ~25 m;
# 0.3 m/s ile ~85 s, kurtarma ve dolaşma payıyla 240 s.
HEDEF_SURE_SINIRI = Duration(seconds=240)


def poz_olustur(nav, x, y, yaw):
    """Haritada (x, y, yaw) noktası için PoseStamped mesajı hazırlar."""
    poz = PoseStamped()
    poz.header.frame_id = 'map'
    poz.header.stamp = nav.get_clock().now().to_msg()
    poz.pose.position.x = x
    poz.pose.position.y = y
    # Düzlemde dönüş: yalnızca z ekseni etrafında → kuaterniyonun z ve w bileşenleri
    poz.pose.orientation.z = math.sin(yaw / 2.0)
    poz.pose.orientation.w = math.cos(yaw / 2.0)
    return poz


def main():
    rclpy.init()
    nav = BasicNavigator(node_name='devriye')
    # Ödev şartı: Gazebo saatini kullan (süre sınırı da simülasyon saatine göre)
    nav.set_parameters([Parameter('use_sim_time', Parameter.Type.BOOL, True)])

    nav.get_logger().info('Nav2 hazır olana kadar bekleniyor...')
    # AMCL ve bt_navigator etkinleşene kadar bekle.
    # Neden waitUntilNav2Active(localizer='amcl') değil? O fonksiyon AMCL'den konum
    # gelmezse /initialpose'a (0, 0, 0) yayınlıyor; yanlış başlangıç testinde AMCL'in
    # tahminini bozar. Başlangıç konumunu AMCL zaten lokalizasyon.launch.py'den aldı.
    nav._waitForNodeToActivate('amcl')
    nav._waitForNodeToActivate('bt_navigator')
    nav.get_logger().info('Gece devriyesi başlıyor: Salon 1 → Salon 2 → Salon 3 → şarj')

    sonuclar = []
    for ad, x, y, yaw in HEDEFLER:
        nav.get_logger().info(f'{ad} hedefine gidiliyor (harita: x={x:.1f}, y={y:.1f})')
        nav.goToPose(poz_olustur(nav, x, y, yaw))

        son_yazilan = None
        while not nav.isTaskComplete():
            geri_bildirim = nav.getFeedback()
            if geri_bildirim is None:
                continue
            # Kalan mesafeyi her tam metrede bir yaz (terminal dolmasın)
            kalan = round(geri_bildirim.distance_remaining)
            if kalan != son_yazilan and geri_bildirim.distance_remaining > 0.0:
                nav.get_logger().info(f'  {ad}: kalan mesafe ~{kalan} m, '
                                      f'kurtarma sayısı {geri_bildirim.number_of_recoveries}')
                son_yazilan = kalan
            # Süre sınırı: navigation_time simülasyon saatiyle ölçülür
            if Duration.from_msg(geri_bildirim.navigation_time) > HEDEF_SURE_SINIRI:
                nav.get_logger().warn(f'  {ad}: süre doldu, hedef iptal ediliyor')
                nav.cancelTask()

        sonuc = nav.getResult()
        if sonuc == TaskResult.SUCCEEDED:
            mesaj = 'şarj istasyonuna dönüldü' if ad == 'Şarj istasyonu' else 'kontrol edildi'
            nav.get_logger().info(f'✔ {ad} {mesaj}')
            sonuclar.append((ad, True))
        else:
            neden = 'iptal edildi' if sonuc == TaskResult.CANCELED else 'ulaşılamadı'
            nav.get_logger().error(f'✘ {ad} {neden}; devriye bir sonraki hedefle sürüyor')
            sonuclar.append((ad, False))

    basarili = sum(1 for _, ok in sonuclar if ok)
    nav.get_logger().info(f'Devriye bitti: {basarili}/{len(sonuclar)} hedef başarılı')
    for ad, ok in sonuclar:
        nav.get_logger().info(f'  {"✔" if ok else "✘"} {ad}')

    nav.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
