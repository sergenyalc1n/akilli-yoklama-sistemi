"""Kamuya acik NTP sunuculari ile saat senkronizasyonu (Gereksinim 1).

NTP, UDP 123 portundan konusur. 48 baytlik bir istek gonderiyoruz,
sunucu bize kendi saatini yolluyor. Aradaki fark = "offset".
Uygulama her zaman "dogru saat = sistem saati + offset" kullanir,
ayrica (izin varsa) Pi'nin sistem saatini de duzeltir.
"""
import socket
import struct
import subprocess
import threading
import time
from datetime import datetime, timedelta

import config

NTP_DELTA = 2208988800  # 1900 ile 1970 arasindaki saniye farki

state = {
    "offset": 0.0,        # saniye
    "server": None,
    "last_sync": None,    # datetime
    "ok": False,
    "message": "Henuz senkronize edilmedi",
    "system_clock_set": False,
}


def _to_unix(sec, frac):
    return sec - NTP_DELTA + frac / 2**32


def query(server, timeout=3):
    """Bir NTP sunucusuna sor -> (offset_saniye, gecikme_saniye)."""
    packet = b"\x1b" + 47 * b"\0"          # LI=0, Surum=3, Mod=3 (istemci)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        t1 = time.time()
        s.sendto(packet, (server, 123))
        data, _ = s.recvfrom(48)
        t4 = time.time()
    if len(data) < 48:
        raise ValueError("kisa cevap")
    t2 = _to_unix(*struct.unpack("!II", data[32:40]))   # sunucu aldi
    t3 = _to_unix(*struct.unpack("!II", data[40:48]))   # sunucu gonderdi
    offset = ((t2 - t1) + (t3 - t4)) / 2
    delay = (t4 - t1) - (t3 - t2)
    return offset, delay


def sync():
    """Listedeki sunuculari sirayla dene, ilk cevap verenle senkronize ol."""
    for server in config.NTP_SERVERS:
        try:
            offset, delay = query(server)
        except Exception as e:  # noqa: BLE001
            state["message"] = "%s cevap vermedi: %s" % (server, e)
            continue
        state.update(offset=offset, server=server, ok=True,
                     last_sync=datetime.now() + timedelta(seconds=offset),
                     message="%s ile senkronize (fark %.3f sn, gecikme %.0f ms)"
                             % (server, offset, delay * 1000))
        if config.SET_SYSTEM_CLOCK and not config.SIMULATE and abs(offset) > 0.5:
            _set_system_clock(time.time() + offset)
        return True
    state["ok"] = False
    return False


def _set_system_clock(unix_ts):
    # sudoers'a eklenen kural sayesinde sifre sormaz
    r = subprocess.run(["sudo", "-n", "/usr/bin/date", "-s", "@%d" % int(unix_ts)],
                       capture_output=True, text=True)
    state["system_clock_set"] = r.returncode == 0
    if r.returncode == 0:
        state["offset"] = 0.0   # sistem saati artik dogru


def now():
    """Uygulamanin kullandigi DOGRU saat."""
    return datetime.now() + timedelta(seconds=state["offset"])


def start_background():
    def loop():
        while True:
            sync()
            time.sleep(config.NTP_SYNC_MINUTES * 60)
    threading.Thread(target=loop, daemon=True).start()
