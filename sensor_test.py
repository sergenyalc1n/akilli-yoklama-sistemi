"""Sadece parmak izi sensorunu dener.
Calistir:  python3 sensor_test.py
"""
import time

import config
from fingerprint import OK, Fingerprint, error_text

print("Sensore baglaniliyor:", config.SERIAL_PORT)
f = Fingerprint(config.SERIAL_PORT, config.SERIAL_BAUD)
print("BAGLANDI! Kapasite:", f.capacity, "| Kayitli parmak sayisi:", f.template_count())
print("Simdi parmagini sensore koy (cikmak icin Ctrl+C)...")
while True:
    if f.get_image() == OK:
        code = f.image_to_template(1)
        if code != OK:
            print("Okuma kotu:", error_text(code))
        else:
            code, page, score = f.search(1)
            if code == OK:
                print("TANINDI -> parmak izi #%d (benzerlik skoru %d)" % (page, score))
            else:
                print("Parmak okundu ama kayitli degil")
        while f.get_image() == OK:   # parmak kalkana kadar bekle
            time.sleep(0.1)
    time.sleep(0.1)
