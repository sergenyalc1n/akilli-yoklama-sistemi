# Parmak İzi ile Akıllı Yoklama Alma Sistemi

**BLM4021 Gömülü Sistemler, 2026-2027 Güz · Takım 8**

Raspberry Pi 2 Model B ve ZFM-40 parmak izi sensörüyle çalışan, kağıtsız yoklama cihazı. Öğrenci parmağını okuttuğunda sistem kimliği doğrular, ders saatini kontrol eder, sonucu yeşil/kırmızı LED ve buzzer ile bildirir, yoklamayı kaydeder ve öğrenciye e-posta gönderir. Tüm yönetim (ders, öğrenci, parmak izi kaydı, raporlar) tarayıcıdan açılan bir web paneliyle yapılır.

🎬 **Demo videosu:** https://youtu.be/hgYkb6gm3ic · 📄 **Rapor:** [Takim_8_Proje_Raporu.pdf](docs/Takim_8_Proje_Raporu.pdf)

![Sistem blok şeması](docs/sekiller/fig1_blok.png)

## Özellikler

| # | İşlev | Nasıl |
|---|---|---|
| 1 | Doğru saat | NTP sunucularından saat senkronizasyonu (`ntp_time.py`) |
| 2 | Öğrenci kaydı | Ad, e-posta, telefon, ders ve parmak izi (web paneli + `attendance.py`) |
| 3 | Geri bildirim | Başarılıda yeşil LED + kısa bip, başarısızda kırmızı LED + uzun bip |
| 4 | Ders saati kontrolü | Ders saati dışındaki okutmalar reddedilir |
| 5 | Log ve rapor | Her deneme SQLite'a yazılır; PDF / Excel / CSV rapor indirilir (`reports.py`) |
| 6 | E-posta | Başarılı yoklamada öğrenciye SMTP ile bildirim (`mailer.py`) |
| 7 | ARM assembly | GPIO, LED, buzzer ve gecikme 32-bit ARMv7 assembly ile (`asm/gpio_asm.S`) |

## Donanım

| Parça | Adet |
|---|---|
| Raspberry Pi 2 Model B (Raspberry Pi OS Lite 32-bit) | 1 |
| ZFM-40 parmak izi sensörü (UART, R307 uyumlu protokol) | 1 |
| 5 mm yeşil LED + 330 Ω direnç | 1 |
| 5 mm kırmızı LED + 330 Ω direnç | 1 |
| 5V aktif buzzer + 2N2222 NPN transistör + 1 kΩ baz direnci | 1 |
| Breadboard, jumper kablolar, 5V 2.5A micro-USB adaptör, microSD kart | – |

### Pin bağlantıları

| Bileşen | Pi pini (fiziksel) | BCM / işlev |
|---|---|---|
| Sensör VCC | Pin 2 | 5V |
| Sensör GND | Pin 14 | GND |
| Sensör TX | Pin 10 | GPIO15 (UART RXD) |
| Sensör RX | Pin 8 | GPIO14 (UART TXD) |
| Yeşil LED (+) → 330 Ω | Pin 11 | GPIO17 |
| Kırmızı LED (+) → 330 Ω | Pin 13 | GPIO27 |
| Buzzer (2N2222 bazı, 1 kΩ üzerinden) | Pin 15 | GPIO22 |
| LED katotları, transistör emetörü | GND | GND |

Sensör `/dev/serial0` üzerinden **57600 baud** ile haberleşir. Pin numaraları `config.py` içinde değiştirilebilir.

## Şemalar

Devre şeması:

![Devre şeması](docs/semalar/schematic.svg)

Tam kablolama:

![Kablolama](docs/semalar/wiring_full.svg)

Adım adım kablolama: [1](docs/semalar/wiring_step1.svg) · [2](docs/semalar/wiring_step2.svg) · [3](docs/semalar/wiring_step3.svg) · [4](docs/semalar/wiring_step4.svg) · [5](docs/semalar/wiring_step5.svg)

Yazılım akışı ve sinyal zamanlaması: [akış diyagramı](docs/sekiller/fig3_akis.png) · [sinyal diyagramı](docs/sekiller/fig4_sinyal.png)

Kurulmuş devre:

<p>
  <img src="docs/sekiller/sekil3a_kutu_on.jpeg" width="45%" alt="Kutunun önü">
  <img src="docs/sekiller/sekil3b_kutu_ic.jpeg" width="45%" alt="Kutunun içi">
</p>

## Kurulum

1. **UART'ı aç.** `sudo raspi-config` → Interface Options → Serial Port: login shell **Hayır**, serial port **Evet**. Yeniden başlat.
2. **Paketleri kur.**
   ```bash
   sudo apt update
   sudo apt install -y python3-flask python3-serial python3-openpyxl python3-reportlab \
                       fonts-dejavu-core build-essential sqlite3
   ```
3. **Kodu indir.**
   ```bash
   git clone https://github.com/sergenyalc1n/akilli-yoklama-sistemi.git ~/yoklama
   ```
4. **Assembly kütüphanesini derle ve donanımı dene.**
   ```bash
   cd ~/yoklama/asm
   make          # libgpioasm.so
   make test     # LED ve buzzer denemesi
   cd ~/yoklama && python3 sensor_test.py   # sensör bağlantı testi
   ```
5. **Ayarları yap.** `config.py` içinde yönetici şifresini, `SECRET_KEY` değerini ve e-posta (Gmail uygulama şifresi) bilgilerini doldur.

## Çalıştırma

```bash
cd ~/yoklama
python3 app.py
```

Tarayıcıdan `http://<pi-ip-adresi>:5000` adresini aç. Varsayılan giriş `admin / yoklama123` (ilk iş `config.py` içinden değiştir).

**Açılışta otomatik başlatma:**
```bash
sudo cp yoklama.service /etc/systemd/system/
sudo systemctl enable --now yoklama
```

**Donanım olmadan (bilgisayarda) deneme:**
```bash
SIMULATE=1 python3 app.py
```

## Dosya yapısı

| Dosya | Görevi |
|---|---|
| `app.py` | Flask web uygulaması: sayfalar, giriş, rapor indirme |
| `attendance.py` | Parmak okuma döngüsü, ders saati kontrolü, parmak izi kaydı |
| `fingerprint.py` | ZFM-40 / R307 UART protokol sürücüsü |
| `hardware.py` | Assembly kütüphanesini `ctypes` ile çağırır |
| `asm/gpio_asm.S` | 32-bit ARMv7 assembly: `/dev/gpiomem` üzerinden GPIO, LED, buzzer, gecikme |
| `ntp_time.py` | NTP ile saat senkronizasyonu |
| `mailer.py` | SMTP e-posta bildirimi |
| `reports.py` | PDF / Excel / CSV rapor üretimi |
| `db.py` | SQLite tabloları |
| `config.py` | Tüm ayarlar |
| `yoklama.service` | systemd servis dosyası |
| `docs/` | Rapor, şemalar ve şekiller |

## Bağlantılar

- 🎬 Demo videosu: https://youtu.be/hgYkb6gm3ic
- 📄 Proje raporu: [docs/Takim_8_Proje_Raporu.pdf](docs/Takim_8_Proje_Raporu.pdf)
