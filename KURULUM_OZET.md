# Parmak İzi ile Akıllı Yoklama Sistemi

Raspberry Pi 2 Model B (32-bit Raspberry Pi OS) + ZFM-40 parmak izi sensörü + yeşil/kırmızı LED + buzzer.
Kısa kurulum özeti:

```bash
sudo apt install -y python3-flask python3-serial python3-openpyxl python3-reportlab fonts-dejavu-core build-essential sqlite3
cd ~/yoklama/asm && make          # ARM assembly kütüphanesi: libgpioasm.so
make test                          # LED + buzzer denemesi
cd ~/yoklama && python3 app.py     # http://<pi-ip>:5000  (admin / yoklama123)
```

Donanımsız denemek için (bilgisayarda): `SIMULATE=1 python3 app.py`

| Dosya | Görevi |
|---|---|
| `app.py` | Web uygulaması (Flask): sayfalar, giriş, rapor indirme |
| `attendance.py` | Parmak okuma döngüsü, ders saati kontrolü, kayıt (enroll) |
| `fingerprint.py` | ZFM-40 / R307 / AS608 UART protokol sürücüsü |
| `hardware.py` | ARM assembly kütüphanesini ctypes ile çağırır |
| `asm/gpio_asm.S` | **32-bit ARM (ARMv7) assembly**: GPIO, LED, buzzer, gecikme |
| `ntp_time.py` | NTP sunucularından saat senkronizasyonu |
| `mailer.py` | SMTP ile e-posta bildirimi |
| `reports.py` | PDF / Excel / CSV rapor |
| `db.py` | SQLite tabloları |
| `config.py` | **Tüm ayarlar burada** |
| `yoklama.service` | Pi açılınca otomatik başlatma |
