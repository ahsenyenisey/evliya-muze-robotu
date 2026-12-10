#!/usr/bin/env python3
"""
EVLİYA müze dünyasını (worlds/muze.sdf) üreten betik.

Neden elle yazmak yerine betikle üretiyoruz?
  Müzede yüzlerce küçük parça var (çini karoları, sütun başlıkları, eserler).
  Bunları tek tek SDF'e yazmak hem çok uzun hem hataya açık. Betikte her eser
  bir fonksiyon; ölçüyü veya yeri değiştirmek tek satır.

Çalıştırma (proje klasöründe):
  python3 ros2_ws/src/evliya_navigation/scripts/muze_olustur.py

KAT PLANI (üstten, ölçüler metre; x → doğu, y → kuzey)

  y=14 ┌───────────────┬───────────────┬─────────────────┐
       │ SALON 1       │ SALON 2       │ SALON 3         │
       │ Osmanlı Sarayı│ Seyahatname   │ Arkeoloji       │
       │  çini pano    │  Piri Reis    │   amforalar     │
       │ ═topu  kaftan │  haritası     ┆  ▭ lahit    T   │
       │               ┆   heykel      │ ○            T  │
       │   kılıçlar    │ küre   rahle  │ ○  sütunlar     │
  y=6.5├────┆ ┆────────┴─────┆ ┆──────┴──────┆ ┆────────┤
       │             ANA KORİDOR                         │
  y=4  ├──┆   ┆────────────────────────────┆   ┆────────┤
       │⚡ EVLİYA       bank      bank      bilet bankosu │
       │      GİRİŞ HOLÜ        ▓ giriş kapısı           │
  y=0  └─────────────────────────────────────────────────┘
      x=0            x=6.5          x=13              x=20

  ┆ ┆ = kapı (1.2 m)    ┆ = salonlar arası kapı    ⚡ = şarj istasyonu (başlangıç)

TASARIM KURALLARI (docs/tasarim.md, bölüm 6):
  - LiDAR yerden ~0.44 m yükseklikte tarıyor. Bu yüzden her eserin bu yüksekliğe
    denk gelen KATI bir kaidesi/gövdesi var (en az 0.5 m). Böylece robot eseri görür.
  - Duvara asılı tablolar, çiniler, halı gibi süsler yalnızca görsel (collision yok):
    robotun önünde engel oluşturmazlar.
  - Salon 1 ve Salon 2 aynı boyutta (yanlış başlangıç testi için benzer), ama
    eserlerin dizilişi farklı (robot gezince farkı anlayabilsin).
  - Tüm modeller basit geometrik şekillerden; internetten model indirilmedi.
"""
import math
import os

PI = math.pi
DUVAR_H = 2.0      # duvar yüksekliği (m): üstten bakınca içerisi görünsün diye 2 m
DUVAR_K = 0.2      # duvar kalınlığı (m)

# ---------------------------------------------------------------- renkler
R = {
    'duvar_krem':  (0.93, 0.90, 0.83),
    'bordo':       (0.48, 0.10, 0.12),   # Salon 1 duvar boyası
    'zumrut':      (0.08, 0.32, 0.30),   # Salon 2 duvar boyası
    'kum':         (0.80, 0.68, 0.50),   # Salon 3 duvar boyası
    'mermer':      (0.92, 0.92, 0.90),
    'mermer_gri':  (0.70, 0.70, 0.72),
    'parke':       (0.55, 0.36, 0.20),
    'parke_koyu':  (0.42, 0.26, 0.14),
    'tas_zemin':   (0.62, 0.58, 0.52),
    'ceviz':       (0.36, 0.22, 0.12),
    'altin':       (0.85, 0.66, 0.20),
    'bronz':       (0.55, 0.38, 0.20),
    'demir':       (0.25, 0.25, 0.27),
    'gumus':       (0.80, 0.82, 0.85),
    'kirmizi':     (0.70, 0.08, 0.10),
    'beyaz':       (0.97, 0.97, 0.95),
    'kobalt':      (0.10, 0.22, 0.62),
    'turkuaz':     (0.10, 0.62, 0.66),
    'cam':         (0.75, 0.88, 0.95),
    'deniz':       (0.25, 0.45, 0.65),
    'parsomen':    (0.90, 0.80, 0.58),
    'kara':        (0.55, 0.42, 0.25),
    'yesil':       (0.20, 0.50, 0.22),
    'yesil_acik':  (0.35, 0.62, 0.30),
    'pismis_toprak': (0.72, 0.38, 0.22),
    'kirec_tasi':  (0.83, 0.78, 0.66),
    'koyu':        (0.12, 0.12, 0.14),
    'led_yesil':   (0.10, 0.95, 0.35),
    'beige':       (0.90, 0.75, 0.60),
}


def mat(renk, saydam=0.0, isik=False):
    r, g, b = R[renk]
    e = f'<emissive>{r} {g} {b} 1</emissive>' if isik else ''
    s = f'<transparency>{saydam}</transparency>' if saydam else ''
    return (f'<material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse>'
            f'<specular>0.1 0.1 0.1 1</specular>{e}</material>{s}')


# ---------------------------------------------------------------- parça yardımcıları
class Model:
    """Tek gövdeli (link), sabit (static) bir model. Parçalar modele göre konumlanır."""

    def __init__(self, ad, x, y, yaw=0.0):
        self.ad, self.x, self.y, self.yaw = ad, x, y, yaw
        self.parcalar = []
        self.n = 0

    def _ekle(self, geo, poz, renk, katı, saydam, isik):
        self.n += 1
        x, y, z, ro, pi_, ya = (list(poz) + [0, 0, 0])[:6]
        p = f'<pose>{x:.3f} {y:.3f} {z:.3f} {ro:.4f} {pi_:.4f} {ya:.4f}</pose>'
        v = f'<visual name="v{self.n}">{p}<geometry>{geo}</geometry>{mat(renk, saydam, isik)}</visual>'
        c = f'<collision name="c{self.n}">{p}<geometry>{geo}</geometry></collision>' if katı else ''
        self.parcalar.append(c + v)

    def kutu(self, poz, boyut, renk, katı=True, saydam=0.0, isik=False):
        self._ekle(f'<box><size>{boyut[0]:.3f} {boyut[1]:.3f} {boyut[2]:.3f}</size></box>',
                   poz, renk, katı, saydam, isik)

    def silindir(self, poz, r, h, renk, katı=True, saydam=0.0, isik=False):
        self._ekle(f'<cylinder><radius>{r:.3f}</radius><length>{h:.3f}</length></cylinder>',
                   poz, renk, katı, saydam, isik)

    def kure(self, poz, r, renk, katı=True, isik=False):
        self._ekle(f'<sphere><radius>{r:.3f}</radius></sphere>', poz, renk, katı, 0.0, isik)

    def sdf(self):
        return (f'<model name="{self.ad}"><static>true</static>'
                f'<pose>{self.x:.3f} {self.y:.3f} 0 0 0 {self.yaw:.4f}</pose>'
                f'<link name="link">{"".join(self.parcalar)}</link></model>\n')


modeller = []


def yeni(ad, x, y, yaw=0.0):
    m = Model(ad, x, y, yaw)
    modeller.append(m)
    return m


# ================================================================ ZEMİNLER
# Gerçek zemin (çarpışma) tek düzlem; üstüne her bölümün kaplaması ince görsel levha.
zemin = yeni('zemin_kaplamalari', 0, 0)
zemin.kutu((10, 2, 0.002), (20, 4, 0.004), 'mermer', katı=False)            # hol: mermer
zemin.kutu((10, 5.25, 0.002), (20, 2.5, 0.004), 'tas_zemin', katı=False)    # koridor: taş
for i, (x0, x1) in enumerate([(0, 6.5), (6.5, 13)]):                         # salon 1-2: parke
    for k in range(int((x1 - x0) / 0.5)):                                    # parke şeritleri
        zemin.kutu((x0 + 0.25 + k * 0.5, 10.25, 0.002), (0.5, 7.5, 0.004),
                   'parke' if k % 2 == 0 else 'parke_koyu', katı=False)
zemin.kutu((16.5, 10.25, 0.002), (7, 7.5, 0.004), 'kum', katı=False)        # salon 3: taş/kum
# Hol: girişten bankoya kırmızı halı
zemin.kutu((10, 1.3, 0.006), (1.6, 2.6, 0.004), 'kirmizi', katı=False)
zemin.kutu((10, 1.3, 0.007), (1.3, 2.4, 0.004), 'bordo', katı=False)

# ================================================================ DUVARLAR
duvar = yeni('duvarlar', 0, 0)


def duvar_x(y, x0, x1, renk='duvar_krem'):
    """y sabit, tam olarak x0 → x1 arasını kaplayan duvar parçası."""
    duvar.kutu(((x0 + x1) / 2, y, DUVAR_H / 2), (x1 - x0, DUVAR_K, DUVAR_H), renk)


def duvar_y(x, y0, y1, renk='duvar_krem'):
    """x sabit, tam olarak y0 → y1 arasını kaplayan duvar parçası."""
    duvar.kutu((x, (y0 + y1) / 2, DUVAR_H / 2), (DUVAR_K, y1 - y0, DUVAR_H), renk)


E = DUVAR_K / 2   # dış duvarlar köşelerde birbirine kavuşsun diye yarım kalınlık uzatılır
# Dış duvarlar
duvar_x(0, -E, 20 + E)
duvar_x(14, -E, 20 + E)
duvar_y(0, 0, 14)
duvar_y(20, 0, 14)
# Hol ↔ koridor (iki geniş geçiş: x 3–5 ve 15–17)
duvar_x(4, 0, 3)
duvar_x(4, 5, 15)
duvar_x(4, 17, 20)
# Koridor ↔ salonlar (salon kapıları 1.2 m: merkezleri x = 3.25, 9.75, 16.5)
duvar_x(6.5, 0, 2.65)
duvar_x(6.5, 3.85, 9.15)
duvar_x(6.5, 10.35, 15.9)
duvar_x(6.5, 17.1, 20)
# Salon 1 ↔ Salon 2 (kapı y 9.4–10.6) ve Salon 2 ↔ Salon 3 (kapı y 12.0–13.2)
# Bu iç kapılar sayesinde koridor kapanırsa robot salonların içinden dolaşabilir.
duvar_y(6.5, 6.5, 9.4)
duvar_y(6.5, 10.6, 14)
duvar_y(13, 6.5, 12.0)
duvar_y(13, 13.2, 14)

# Salon duvar boyaları: her salonun iç yüzlerine ince renkli levha (sadece görsel).
# Duvar yüzünün hemen önünde, 1.6 m yüksekliğinde; üstte krem şerit kalır.
boya = yeni('duvar_boyalari', 0, 0)
IC = E + 0.006   # duvar merkezinden boya levhasına uzaklık


def boya_x(y, x0, x1, renk):
    boya.kutu(((x0 + x1) / 2, y, 0.85), (x1 - x0, 0.01, 1.6), renk, katı=False)


def boya_y(x, y0, y1, renk):
    boya.kutu((x, (y0 + y1) / 2, 0.85), (0.01, y1 - y0, 1.6), renk, katı=False)


# Her salon: (renk, kuzey x aralığı, batı x, batı y aralıkları, doğu x, doğu y aralıkları,
#             güney x aralıkları). Aralıklar kapı boşluklarını atlar.
SALONLAR = [
    ('bordo',  (0, 6.5),  0,   [(6.5, 14)],               6.5, [(6.5, 9.4), (10.6, 14)],
     [(0, 2.65), (3.85, 6.5)]),
    ('zumrut', (6.5, 13), 6.5, [(6.5, 9.4), (10.6, 14)],  13,  [(6.5, 12.0), (13.2, 14)],
     [(6.5, 9.15), (10.35, 13)]),
    ('kum',    (13, 20),  13,  [(6.5, 12.0), (13.2, 14)], 20,  [(6.5, 14)],
     [(13, 15.9), (17.1, 20)]),
]


def kirp(a, b, duvarlar):
    """Aralığın duvar merkezine denk gelen uçlarını yarım duvar kalınlığı kadar kısalt."""
    return (a + E if a in duvarlar else a, b - E if b in duvarlar else b)


for renk, (kx0, kx1), bx, b_ar, dx, d_ar, g_ar in SALONLAR:
    DIK = (0, 6.5, 13, 20)       # x'teki duvar merkezleri
    YAT = (6.5, 14)              # y'deki duvar merkezleri
    boya_x(14 - IC, *kirp(kx0, kx1, DIK), renk)
    for (y0, y1) in b_ar:
        boya_y(bx + IC, *kirp(y0, y1, YAT), renk)
    for (y0, y1) in d_ar:
        boya_y(dx - IC, *kirp(y0, y1, YAT), renk)
    for (x0, x1) in g_ar:
        boya_x(6.5 + IC, *kirp(x0, x1, DIK), renk)

# Kapı kasaları: her salon kapısının iki yanında pirinç/altın pervaz (görsel)
for xm in (3.25, 9.75, 16.5):
    for s in (-1, 1):
        duvar.kutu((xm + s * 0.62, 6.5, 1.0), (0.06, DUVAR_K + 0.04, 2.0), 'altin', katı=False)
    duvar.kutu((xm, 6.5, 1.97), (1.3, DUVAR_K + 0.04, 0.06), 'altin', katı=False)

# ================================================================ SALON 1: OSMANLI SARAYI
# --- Şahi topu: Fatih'in İstanbul kuşatmasındaki dev bronz top (yatay namlu + ahşap kızak)
top = yeni('sahi_topu', 1.9, 12.4)
top.kutu((0, 0, 0.2), (2.4, 0.9, 0.4), 'ceviz')                            # ahşap kızak (katı)
top.silindir((0, 0, 0.62, 0, PI / 2, 0), 0.24, 2.3, 'bronz')               # namlu
top.silindir((-1.15, 0, 0.62, 0, PI / 2, 0), 0.30, 0.18, 'bronz')          # kuyruk (dip)
top.kure((-1.3, 0, 0.62), 0.12, 'bronz')                                   # dip topuzu
top.silindir((1.12, 0, 0.62, 0, PI / 2, 0), 0.28, 0.1, 'altin')            # ağız halkası
top.silindir((0.3, 0, 0.62, 0, PI / 2, 0), 0.255, 0.06, 'altin')           # süs halkası
for x in (-0.7, 0.7):                                                     # top gülleleri
    top.kure((x, -0.75, 0.15), 0.15, 'demir')

# --- Kaftan vitrini: cam fanus içinde mankende padişah kaftanı ve sarık
kaftan = yeni('kaftan_vitrini', 5.3, 12.9)
kaftan.kutu((0, 0, 0.3), (0.9, 0.9, 0.6), 'ceviz')                         # kaide (katı)
kaftan.kutu((0, 0, 0.62), (0.95, 0.95, 0.04), 'altin', katı=False)         # kaide pervazı
kaftan.silindir((0, 0, 1.05), 0.24, 0.85, 'kirmizi', katı=False)           # kaftan
kaftan.silindir((0, 0, 1.18), 0.245, 0.06, 'altin', katı=False)            # kuşak
kaftan.kure((0, 0, 1.6), 0.12, 'beige', katı=False)                        # baş
kaftan.silindir((0, 0, 1.74), 0.15, 0.14, 'beyaz', katı=False)             # sarık
kaftan.kure((0.0, 0.0, 1.83), 0.06, 'kirmizi', katı=False)                 # sarık tepesi
kaftan.kutu((0, 0, 1.3), (0.88, 0.88, 1.3), 'cam', katı=False, saydam=0.75)  # cam fanus

# --- İznik çini panosu: kuzey duvarında kobalt/turkuaz/beyaz karolar (görsel)
cini = yeni('iznik_cini_panosu', 3.0, 14 - DUVAR_K / 2 - 0.02)
cini.kutu((0, 0, 1.05), (3.3, 0.02, 1.5), 'altin', katı=False)            # çerçeve
desen = ['kobalt', 'turkuaz', 'beyaz', 'turkuaz']
for i in range(11):
    for j in range(5):
        renk = desen[(i + j) % 4] if (i + j) % 3 else 'kirmizi' if (i * j) % 5 == 0 else 'kobalt'
        cini.kutu((-1.5 + i * 0.3, -0.012, 0.45 + j * 0.3), (0.27, 0.01, 0.27), renk, katı=False)

# --- Kılıç vitrini: alçak masa vitrin, cam altında üç kılıç ve bir kalkan
kilic = yeni('kilic_vitrini', 3.2, 9.9)
kilic.kutu((0, 0, 0.42), (1.8, 0.7, 0.84), 'ceviz')                        # masa gövdesi (katı)
kilic.kutu((0, 0, 0.86), (1.82, 0.72, 0.04), 'altin', katı=False)
for k, y in enumerate((-0.2, 0.0, 0.2)):
    kilic.kutu((-0.05, y, 0.9), (1.3, 0.04, 0.02), 'gumus', katı=False)    # kılıç ağzı
    kilic.kutu((0.68, y, 0.9), (0.2, 0.05, 0.03), 'altin', katı=False)     # kabza
kilic.silindir((-0.75, 0, 0.9), 0.18, 0.03, 'bronz', katı=False)          # kalkan
kilic.kutu((0, 0, 1.03), (1.78, 0.68, 0.3), 'cam', katı=False, saydam=0.75)

# ================================================================ SALON 2: SEYAHATNAME
# --- Evliya Çelebi heykeli: mermer kaide üstünde bronz heykel (robotumuzun adaşı)
heykel = yeni('evliya_celebi_heykeli', 9.75, 11.6, yaw=-PI / 2)
heykel.silindir((0, 0, 0.45), 0.5, 0.9, 'mermer')                          # kaide (katı)
heykel.silindir((0, 0, 0.92), 0.52, 0.04, 'altin', katı=False)
heykel.silindir((0, 0, 1.4), 0.24, 0.9, 'bronz', katı=False)               # cüppe
heykel.kure((0, 0, 1.82), 0.2, 'bronz', katı=False)                        # omuzlar
heykel.kure((0, 0, 2.05), 0.13, 'bronz', katı=False)                       # baş
heykel.silindir((0, 0, 2.22), 0.16, 0.16, 'bronz', katı=False)             # kavuk
heykel.kure((0, 0, 2.32), 0.09, 'bronz', katı=False)
heykel.kutu((0.22, 0.0, 1.55, 0, -0.5, 0), (0.25, 0.18, 0.04), 'bronz', katı=False)  # açık defter
heykel.silindir((0.18, -0.12, 1.25, 0.3, 0, 0), 0.03, 1.2, 'bronz', katı=False)      # asa

# --- Dev dünya küresi: ahşap ayak üstünde mavi küre, yeşil kıtalar, pirinç meridyen
kure = yeni('dunya_kuresi', 7.9, 8.4)
kure.silindir((0, 0, 0.35), 0.3, 0.7, 'ceviz')                             # ayak (katı)
kure.silindir((0, 0, 0.72), 0.36, 0.04, 'altin', katı=False)
kure.kure((0, 0, 1.25), 0.5, 'deniz', katı=False)
for (a, b) in [(0.3, 0.2), (-0.2, 0.9), (1.6, 0.4), (2.6, -0.3), (3.8, 0.1), (4.9, 0.6)]:
    kure.kure((0.42 * math.cos(a) * math.cos(b), 0.42 * math.sin(a) * math.cos(b),
               1.25 + 0.42 * math.sin(b)), 0.14, 'yesil_acik', katı=False)
kure.silindir((0, 0, 1.25, PI / 2, 0, 0), 0.56, 0.03, 'altin', katı=False)  # meridyen halkası

# --- Piri Reis haritası: kuzey duvarında parşömen; deniz, kıyılar, pusula gülü (görsel)
harita = yeni('piri_reis_haritasi', 9.75, 14 - DUVAR_K / 2 - 0.02)
harita.kutu((0, 0, 1.1), (2.8, 0.02, 1.6), 'altin', katı=False)
harita.kutu((0, -0.011, 1.1), (2.6, 0.01, 1.4), 'parsomen', katı=False)
harita.kutu((0.2, -0.016, 1.05), (1.4, 0.01, 1.1), 'deniz', katı=False)
for (x, z, w, h) in [(-0.95, 1.3, 0.6, 0.9), (-0.7, 0.75, 0.5, 0.35), (0.95, 1.4, 0.4, 0.5),
                     (1.0, 0.8, 0.35, 0.45)]:
    harita.kutu((x, -0.02, z), (w, 0.01, h), 'kara', katı=False)
harita.silindir((0.3, -0.022, 1.1, PI / 2, 0, 0), 0.18, 0.01, 'kirmizi', katı=False)
harita.silindir((0.3, -0.026, 1.1, PI / 2, 0, 0), 0.08, 0.01, 'altin', katı=False)

# --- İki rahle: Seyahatname ciltlerinin açık durduğu X biçimli kitap sehpaları
for k, y in enumerate((8.3, 9.9)):
    r = yeni(f'seyahatname_rahlesi_{k + 1}', 11.9, y)
    r.kutu((0, 0, 0.35), (0.6, 0.6, 0.7), 'mermer_gri')                     # kaide (katı)
    r.kutu((0, -0.12, 0.88, 0.5, 0, 0), (0.5, 0.3, 0.03), 'ceviz', katı=False)
    r.kutu((0, 0.12, 0.88, -0.5, 0, 0), (0.5, 0.3, 0.03), 'ceviz', katı=False)
    r.kutu((0, -0.1, 0.92, 0.5, 0, 0), (0.36, 0.22, 0.03), 'parsomen', katı=False)
    r.kutu((0, 0.1, 0.92, -0.5, 0, 0), (0.36, 0.22, 0.03), 'parsomen', katı=False)
    r.kutu((0, 0, 1.12), (0.58, 0.58, 0.5), 'cam', katı=False, saydam=0.8)

# ================================================================ SALON 3: ARKEOLOJİ
# --- İskender lahdi: mermer sanduka, kabartma kuşağı, beşik çatı kapak
lahit = yeni('iskender_lahdi', 16.9, 10.9)
lahit.kutu((0, 0, 0.12), (2.6, 1.2, 0.24), 'mermer_gri')                   # taban (katı)
lahit.kutu((0, 0, 0.7), (2.4, 1.0, 0.95), 'mermer')                        # sanduka (katı)
lahit.kutu((0, 0, 0.85), (2.42, 1.02, 0.28), 'kirec_tasi', katı=False)     # kabartma kuşağı
for i in range(8):                                                        # kabartma figürleri
    lahit.kutu((-1.05 + i * 0.3, 0.515, 0.85), (0.12, 0.01, 0.22), 'kum', katı=False)
    lahit.kutu((-1.05 + i * 0.3, -0.515, 0.85), (0.12, 0.01, 0.22), 'kum', katı=False)
lahit.kutu((0, 0, 1.22), (2.5, 1.1, 0.1), 'mermer', katı=False)            # kapak
lahit.kutu((0, 0.27, 1.38, 0.55, 0, 0), (2.5, 0.62, 0.06), 'mermer', katı=False)   # beşik çatı
lahit.kutu((0, -0.27, 1.38, -0.55, 0, 0), (2.5, 0.62, 0.06), 'mermer', katı=False)

# --- Göbeklitepe T-dikilitaşları: dünyanın bilinen en eski tapınağından iki dikme
for k, y in enumerate((8.1, 9.7)):
    t = yeni(f'gobeklitepe_dikilitasi_{k + 1}', 18.9, y, yaw=PI / 2)
    t.kutu((0, 0, 0.08), (0.9, 0.6, 0.16), 'tas_zemin')                    # taban
    t.kutu((0, 0, 0.9), (0.32, 0.22, 1.6), 'kirec_tasi')                   # gövde (katı)
    t.kutu((0, 0, 1.85), (1.1, 0.3, 0.35), 'kirec_tasi', katı=False)       # T başlığı
    t.kutu((0.0, 0.115, 1.0), (0.04, 0.01, 0.8), 'kum', katı=False)        # kol kabartmaları
    t.kutu((0.12, 0.115, 1.25), (0.16, 0.01, 0.15), 'kum', katı=False)     # tilki kabartması

# --- Antik sütunlar: kaide + yivli gövde + başlık (İyon düzeni)
for k, y in enumerate((8.3, 10.2)):
    s = yeni(f'antik_sutun_{k + 1}', 14.6, y)
    s.kutu((0, 0, 0.1), (0.6, 0.6, 0.2), 'mermer_gri')                     # kaide
    s.silindir((0, 0, 1.15), 0.22, 1.9, 'mermer')                          # gövde (katı)
    for a in range(8):                                                    # yivler
        s.kutu((0.22 * math.cos(a * PI / 4), 0.22 * math.sin(a * PI / 4), 1.15, 0, 0, a * PI / 4),
               (0.02, 0.03, 1.8), 'mermer_gri', katı=False)
    s.kutu((0, 0, 2.15), (0.65, 0.4, 0.12), 'mermer', katı=False)          # başlık
    s.silindir((0.3, 0, 2.08, PI / 2, 0, 0), 0.07, 0.42, 'mermer', katı=False)   # volütler
    s.silindir((-0.3, 0, 2.08, PI / 2, 0, 0), 0.07, 0.42, 'mermer', katı=False)

# --- Amfora sergisi: uzun kaide üstünde dört pişmiş toprak amfora
amf = yeni('amfora_sergisi', 17.6, 13.45)
amf.kutu((0, 0, 0.3), (2.4, 0.5, 0.6), 'mermer_gri')                       # kaide (katı)
for i, x in enumerate((-0.9, -0.3, 0.3, 0.9)):
    h = 0.0 if i % 2 == 0 else 0.06
    amf.kure((x, 0, 0.82 + h), 0.17, 'pismis_toprak', katı=False)          # gövde
    amf.silindir((x, 0, 1.03 + h), 0.06, 0.22, 'pismis_toprak', katı=False)  # boyun
    amf.silindir((x, 0, 1.15 + h), 0.08, 0.03, 'pismis_toprak', katı=False)  # ağız
    amf.silindir((x, 0, 0.62 + h), 0.05, 0.12, 'pismis_toprak', katı=False)  # sivri dip
    for s_ in (-1, 1):                                                    # kulplar
        amf.kutu((x + s_ * 0.1, 0, 1.02 + h), (0.03, 0.03, 0.16), 'pismis_toprak', katı=False)

# ================================================================ ANA KORİDOR
# Duvar tabloları (görsel): koridorun güney duvarında altın çerçeveli tablolar
for k, (x, renk) in enumerate([(7.0, 'kobalt'), (10.0, 'kirmizi'), (13.0, 'yesil')]):
    t = yeni(f'koridor_tablosu_{k + 1}', x, 4 + DUVAR_K / 2 + 0.02)
    t.kutu((0, 0, 1.25), (1.2, 0.02, 0.85), 'altin', katı=False)
    t.kutu((0, 0.012, 1.25), (1.05, 0.01, 0.7), 'parsomen', katı=False)
    t.kutu((0, 0.016, 1.2), (0.7, 0.01, 0.4), renk, katı=False)
    t.kure((0.25, 0.02, 1.38), 0.08, 'altin', katı=False)

# Saksı bitkileri: koridorun iki ucunda ve holde (katı saksı + yeşil yaprak kümesi)
for k, (x, y) in enumerate([(0.55, 5.25), (19.45, 5.25), (19.4, 0.6), (6.0, 0.55)]):
    b = yeni(f'saksi_bitkisi_{k + 1}', x, y)
    b.silindir((0, 0, 0.27), 0.25, 0.54, 'pismis_toprak')                  # saksı (katı)
    b.kure((0, 0, 0.85), 0.38, 'yesil', katı=False)
    b.kure((0.15, 0.1, 1.15), 0.25, 'yesil_acik', katı=False)
    b.kure((-0.12, -0.1, 1.1), 0.22, 'yesil', katı=False)

# ================================================================ GİRİŞ HOLÜ
# Bilet bankosu: ahşap gövde, mermer tezgâh
banko = yeni('bilet_bankosu', 14.6, 1.0)
banko.kutu((0, 0, 0.52), (3.0, 0.7, 1.04), 'ceviz')                         # gövde (katı)
banko.kutu((0, 0, 1.06), (3.1, 0.8, 0.05), 'mermer', katı=False)
banko.kutu((0, 0.355, 0.6), (2.6, 0.01, 0.15), 'altin', katı=False)        # pirinç şerit
banko.kutu((-0.8, 0, 1.2), (0.45, 0.04, 0.3), 'koyu', katı=False)          # bilet ekranı

# Bekleme bankları: yanları kapalı ahşap bank (LiDAR'ın görebileceği yükseklikte, 0.5 m)
for k, x in enumerate((7.8, 12.2)):
    b = yeni(f'bekleme_banki_{k + 1}', x, 3.45)
    b.kutu((0, 0, 0.25), (1.8, 0.45, 0.5), 'ceviz')
    b.kutu((0, 0, 0.51), (1.85, 0.5, 0.04), 'parke', katı=False)

# Müze giriş kapısı (gece kapalı): güney duvarında çift kanatlı ahşap kapı (görsel)
kapi = yeni('giris_kapisi', 10.0, DUVAR_K / 2 + 0.02)
kapi.kutu((0, 0, 1.15), (2.3, 0.03, 2.3), 'altin', katı=False)
for s_ in (-1, 1):
    kapi.kutu((s_ * 0.53, 0.01, 1.1), (1.0, 0.03, 2.15), 'ceviz', katı=False)
    kapi.kure((s_ * 0.1, 0.03, 1.1), 0.04, 'altin', katı=False)

# Şarj istasyonu: EVLİYA'nın gece başladığı ve döndüğü yer (batı duvarı)
sarj = yeni('sarj_istasyonu', DUVAR_K / 2 + 0.1, 2.0)
sarj.kutu((0, 0, 0.3), (0.2, 0.6, 0.6), 'koyu')                            # gövde (katı)
sarj.kutu((0.25, 0, 0.005), (0.5, 0.7, 0.01), 'gumus', katı=False)          # yer plakası
sarj.kure((0.1, 0, 0.5), 0.04, 'led_yesil', katı=False, isik=True)         # durum ışığı
sarj.kutu((0.105, 0, 0.3), (0.01, 0.4, 0.06), 'altin', katı=False)

# ================================================================ SDF ÇIKTISI
BASLIK = '''<?xml version="1.0" ?>
<!--
  EVLİYA müze dünyası. BU DOSYA OTOMATİK ÜRETİLİR:
    scripts/muze_olustur.py dosyasını düzenleyip yeniden çalıştırın.
  Kat planı ve tasarım kuralları için o betiğin başındaki açıklamaya bakın.
-->
<sdf version="1.10">
  <world name="muze">

    <!-- Fizik: 2 ms adım; yazılımsal render altında işlemciyi rahatlatır -->
    <physics name="2ms" type="ignored">
      <max_step_size>0.002</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>

    <!-- Dünya eklentileri. Dünya dosyasında eklenti tanımlanınca varsayılanlar
         yüklenmez, bu yüzden hepsini açıkça yazıyoruz. -->
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <!-- LiDAR (gpu_lidar) bu sistem olmadan veri üretmez; ogre: hafif render motoru -->
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre</render_engine>
    </plugin>

    <scene>
      <ambient>0.55 0.55 0.6 1</ambient>
      <background>0.06 0.08 0.16 1</background>  <!-- gece: lacivert gökyüzü -->
      <shadows>false</shadows>                    <!-- gölgeler yazılımsal render'da çok yavaş -->
    </scene>

    <light type="directional" name="ay_isigi">
      <cast_shadows>false</cast_shadows>
      <pose>10 7 15 0 0 0</pose>
      <diffuse>0.85 0.85 0.9 1</diffuse>
      <specular>0.1 0.1 0.1 1</specular>
      <direction>-0.3 0.4 -1</direction>
    </light>

    <!-- Asıl zemin: tek bir düz düzlem (çarpışma için) -->
    <model name="zemin">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>40 40</size></plane></geometry>
        </collision>
        <visual name="visual">
          <geometry><plane><normal>0 0 1</normal><size>40 40</size></plane></geometry>
          <material><ambient>0.2 0.2 0.22 1</ambient><diffuse>0.2 0.2 0.22 1</diffuse></material>
        </visual>
      </link>
    </model>

'''

if __name__ == '__main__':
    hedef = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'worlds', 'muze.sdf')
    with open(hedef, 'w', encoding='utf-8') as f:
        f.write(BASLIK)
        for m in modeller:
            f.write('    ' + m.sdf())
        f.write('\n  </world>\n</sdf>\n')
    parca = sum(len(m.parcalar) for m in modeller)
    print(f'{os.path.normpath(hedef)} yazıldı: {len(modeller)} model, {parca} parça')
