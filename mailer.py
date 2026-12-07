"""Basarili yoklamada ogrenciye e-posta (Gereksinim 6)."""
import smtplib
import ssl
import threading
from email.message import EmailMessage
from email.utils import formataddr

import config


def _send(to_addr, subject, body):
    if not config.SMTP_USER:
        print("[E-POSTA] SMTP ayarlanmamis, gonderilmedi ->", to_addr, "|", subject)
        return
    msg = EmailMessage()
    msg["From"] = formataddr((config.SMTP_FROM_NAME, config.SMTP_USER))
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
        print("[E-POSTA] Gonderildi ->", to_addr)
    except Exception as e:  # noqa: BLE001
        print("[E-POSTA] HATA:", e)


def send_attendance_mail(student, course, when):
    subject = "Yoklama alındı: %s" % course["code"]
    body = (
        "Merhaba %s,\n\n"
        "%s - %s dersi için yoklaman %s saatinde başarıyla alındı.\n\n"
        "Bu e-posta otomatik gönderilmiştir.\n%s"
        % (student["name"], course["code"], course["name"],
           when.strftime("%d.%m.%Y %H:%M:%S"), config.SMTP_FROM_NAME))
    # Okuyucuyu bekletmemek icin arka planda gonder
    threading.Thread(target=_send, args=(student["email"], subject, body),
                     daemon=True).start()
