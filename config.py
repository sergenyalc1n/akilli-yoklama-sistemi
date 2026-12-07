"""AYARLAR - Sadece bu dosyayi duzenlemen yeterli."""
import os

# --- Yonetici girisi (web panelinde ilk ekran) ---
ADMIN_USER = "admin"
ADMIN_PASSWORD = "yoklama123"          # MUTLAKA degistir!
SECRET_KEY = "buraya-rastgele-uzun-bir-yazi-yaz"

# --- Donanim ---
# SIMULATE=1 ile calistirirsan sensor/LED olmadan bilgisayarda da calisir.
SIMULATE = os.environ.get("SIMULATE", "0") == "1"
SERIAL_PORT = "/dev/serial0"           # Pi'nin UART portu (GPIO14/15)
SERIAL_BAUD = 57600                    # Sensorun varsayilan hizi
PIN_GREEN = 17                         # Yesil LED  -> fiziksel pin 11
PIN_RED = 27                           # Kirmizi LED -> fiziksel pin 13
PIN_BUZZER = 22                        # Buzzer      -> fiziksel pin 15

# --- Zaman / NTP ---
NTP_SERVERS = ["tr.pool.ntp.org", "time.google.com", "pool.ntp.org"]
NTP_SYNC_MINUTES = 60                  # Kac dakikada bir saat kontrol edilsin
SET_SYSTEM_CLOCK = True                # Pi'nin saatini de duzelt (sudoers ayari ister)

# --- E-posta (SMTP) ---  Gmail icin "Uygulama sifresi" kullan
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = ""                         # ornek: grubumuz.yoklama@gmail.com
SMTP_PASSWORD = ""                     # 16 haneli uygulama sifresi (bosluksuz)
SMTP_FROM_NAME = "Akıllı Yoklama Sistemi"

# --- Dosyalar ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "yoklama.db")
ASM_LIB = os.path.join(BASE_DIR, "asm", "libgpioasm.so")
PDF_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
