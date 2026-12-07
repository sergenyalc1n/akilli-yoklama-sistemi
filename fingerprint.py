"""ZFM-40 / ZFM-20 / R307 / R503 / AS608 parmak izi sensoru icin kucuk surucu.

Bu sensorlerin hepsi ayni "ZhianTec" UART protokolunu konusur.
Her paket su sekildedir:

    EF 01 | FF FF FF FF | tur | uzunluk(2) | veri ... | toplam(2)

Biz sadece ihtiyacimiz olan komutlari yazdik.
"""
import struct
import time

import serial

HEADER = b"\xEF\x01"
ADDRESS = b"\xFF\xFF\xFF\xFF"

CMD_PACKET = 0x01
DATA_PACKET = 0x02
ACK_PACKET = 0x07
END_PACKET = 0x08

OK = 0x00
NO_FINGER = 0x02
NOT_FOUND = 0x09

# Sensorden donen hata kodlarinin Turkce aciklamalari
ERRORS = {
    0x01: "Paket alinirken hata",
    0x02: "Sensorde parmak yok",
    0x03: "Parmak goruntusu alinamadi",
    0x06: "Goruntu cok daginik",
    0x07: "Goruntude yeterli nokta yok",
    0x09: "Parmak izi bulunamadi",
    0x0A: "Iki okuma birbirini tutmadi",
    0x0B: "Sayfa numarasi hafiza disinda",
    0x18: "Flash yazma hatasi",
}


class FingerprintError(Exception):
    pass


class Fingerprint:
    def __init__(self, port="/dev/serial0", baud=57600, timeout=2.0):
        self.ser = serial.Serial(port, baud, timeout=timeout)
        self.capacity = 300
        self.packet_size = 128
        if not self.verify_password():
            raise FingerprintError("Sensor cevap vermedi (TX/RX kablolarini kontrol et)")
        self.read_parameters()

    # ------------------------------------------------------------ alt seviye
    def _send(self, pid, payload):
        length = len(payload) + 2
        body = bytes([pid]) + struct.pack(">H", length) + payload
        checksum = sum(body) & 0xFFFF
        self.ser.write(HEADER + ADDRESS + body + struct.pack(">H", checksum))

    def _read_exact(self, n):
        data = self.ser.read(n)
        if len(data) != n:
            raise FingerprintError("Sensorden cevap gelmedi (zaman asimi)")
        return data

    def _receive(self):
        # Basligi (EF 01) bulana kadar oku
        prev = b""
        deadline = time.time() + 3
        while True:
            b = self._read_exact(1)
            if prev == b"\xEF" and b == b"\x01":
                break
            prev = b
            if time.time() > deadline:
                raise FingerprintError("Paket basligi bulunamadi")
        self._read_exact(4)  # adres
        pid = self._read_exact(1)[0]
        length = struct.unpack(">H", self._read_exact(2))[0]
        payload = self._read_exact(length - 2)
        checksum = struct.unpack(">H", self._read_exact(2))[0]
        calc = (pid + (length >> 8) + (length & 0xFF) + sum(payload)) & 0xFFFF
        if calc != checksum:
            raise FingerprintError("Bozuk paket (checksum)")
        return pid, payload

    def _command(self, payload):
        """Komut gonder, onay (ACK) paketini al. (kod, kalan_veri) dondurur."""
        self._send(CMD_PACKET, payload)
        pid, data = self._receive()
        if pid != ACK_PACKET:
            raise FingerprintError("Beklenmeyen paket turu")
        return data[0], data[1:]

    # ------------------------------------------------------------ komutlar
    def verify_password(self, password=0):
        try:
            code, _ = self._command(b"\x13" + struct.pack(">I", password))
            return code == OK
        except FingerprintError:
            return False

    def read_parameters(self):
        code, data = self._command(b"\x0F")
        if code == OK and len(data) >= 16:
            self.capacity = struct.unpack(">H", data[4:6])[0]
            self.packet_size = 32 << struct.unpack(">H", data[12:14])[0]

    def get_image(self):
        """Parmak varsa OK(0), yoksa NO_FINGER(2) dondurur."""
        code, _ = self._command(b"\x01")
        return code

    def image_to_template(self, buffer_id=1):
        code, _ = self._command(bytes([0x02, buffer_id]))
        return code

    def create_model(self):
        code, _ = self._command(b"\x05")
        return code

    def store(self, page_id, buffer_id=1):
        code, _ = self._command(bytes([0x06, buffer_id]) + struct.pack(">H", page_id))
        return code

    def search(self, buffer_id=1):
        """(kod, sayfa_no, skor) dondurur."""
        code, data = self._command(
            bytes([0x04, buffer_id]) + struct.pack(">HH", 0, self.capacity))
        if code == OK:
            page, score = struct.unpack(">HH", data[:4])
            return code, page, score
        return code, None, 0

    def delete(self, page_id):
        code, _ = self._command(b"\x0C" + struct.pack(">HH", page_id, 1))
        return code

    def template_count(self):
        code, data = self._command(b"\x1D")
        return struct.unpack(">H", data[:2])[0] if code == OK else 0

    def download_template(self, buffer_id=1):
        """Sablonu (parmak izi verisi) sensorden bilgisayara indirir -> bytes."""
        code, _ = self._command(bytes([0x08, buffer_id]))
        if code != OK:
            return None
        result = b""
        while True:
            pid, data = self._receive()
            result += data
            if pid == END_PACKET:
                return result
            if pid != DATA_PACKET:
                return None

    def close(self):
        self.ser.close()


def error_text(code):
    return ERRORS.get(code, "Bilinmeyen hata (kod 0x%02X)" % code)
