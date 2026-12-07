"""Yoklamanin beyni: parmak okuma dongusu, kural kontrolleri, kayit.

Gereksinim 3: Basarili -> yesil LED + ses, basarisiz -> kirmizi LED + ses
Gereksinim 4: Sadece dersin saat araliginda yoklama kabul edilir
Gereksinim 5: Her deneme 'attempts' tablosuna yazilir
"""
import sqlite3
import threading
import time
from collections import deque

import config
import db
import hardware
import mailer
import ntp_time

sensor = None                      # Fingerprint nesnesi (simulasyonda None)
sensor_lock = threading.Lock()     # Sensoru ayni anda tek is kullansin
recent = deque(maxlen=15)          # Panelde gosterilen son olaylar
enroll_state = {"active": False, "student_id": None, "message": "", "done": False, "ok": False}


# ------------------------------------------------------------------ kurallar
def active_courses(now):
    """Su an saat araligi icinde olan dersler."""
    hm = now.strftime("%H:%M")
    return db.query("SELECT * FROM courses WHERE weekday = ? AND start_time <= ? AND end_time >= ?",
                    (now.weekday(), hm, hm))


def _log(now, student, course, result, reason):
    db.execute("INSERT INTO attempts (ts, student_id, course_id, result, reason) VALUES (?,?,?,?,?)",
               (now.strftime("%Y-%m-%d %H:%M:%S"),
                student["id"] if student else None,
                course["id"] if course else None, result, reason))
    recent.appendleft({"ts": now.strftime("%H:%M:%S"),
                       "name": student["name"] if student else "Tanınmayan parmak",
                       "course": course["code"] if course else "-",
                       "result": result, "reason": reason})
    print("[YOKLAMA]", result, "|", reason, "|", student["name"] if student else "-")


def process_finger(finger_id, fail_reason="Parmak izi tanınmadı"):
    """Okunan parmak (sensor sayfa no) icin yoklama kararini ver."""
    now = ntp_time.now()
    if finger_id is None:
        _log(now, None, None, "BASARISIZ", fail_reason)
        hardware.failure()
        return "BASARISIZ"

    student = db.query("SELECT * FROM students WHERE finger_id = ?", (finger_id,), one=True)
    if student is None:
        _log(now, None, None, "BASARISIZ", "Sensörde var ama veritabanında kayıtlı değil (#%d)" % finger_id)
        hardware.failure()
        return "BASARISIZ"

    courses = active_courses(now)
    if not courses:
        _log(now, student, None, "BASARISIZ", "Şu an yoklama saati olan bir ders yok")
        hardware.failure()
        return "BASARISIZ"

    enrolled = db.query("SELECT course_id FROM enrollments WHERE student_id = ?", (student["id"],))
    enrolled_ids = {r["course_id"] for r in enrolled}
    course = next((c for c in courses if c["id"] in enrolled_ids), None)
    if course is None:
        _log(now, student, courses[0], "BASARISIZ", "Öğrenci bu derse kayıtlı değil")
        hardware.failure()
        return "BASARISIZ"

    try:
        db.execute("INSERT INTO attendance (ts, day, student_id, course_id) VALUES (?,?,?,?)",
                   (now.strftime("%Y-%m-%d %H:%M:%S"), now.strftime("%Y-%m-%d"),
                    student["id"], course["id"]))
    except sqlite3.IntegrityError:
        _log(now, student, course, "BASARILI", "Yoklama zaten alınmıştı (tekrar okutma)")
        hardware.success()
        return "BASARILI"

    _log(now, student, course, "BASARILI", "Yoklama alındı")
    mailer.send_attendance_mail(student, course, now)
    hardware.success()
    return "BASARILI"


# ------------------------------------------------------------------ sensor dongusu
def _wait_finger(present, timeout):
    """present=True: parmak gelene kadar, False: parmak kalkana kadar bekle."""
    from fingerprint import OK
    end = time.time() + timeout
    while time.time() < end:
        got = sensor.get_image() == OK
        if got == present:
            return True
        time.sleep(0.1)
    return False


def scanner_loop():
    from fingerprint import OK, FingerprintError, error_text
    print("[SENSOR] Okuma dongusu basladi. Parmak bekleniyor...")
    while True:
        if enroll_state["active"]:
            time.sleep(0.3)
            continue
        try:
            with sensor_lock:
                if sensor.get_image() != OK:
                    finger = False
                else:
                    finger = True
                    code = sensor.image_to_template(1)
                    if code != OK:
                        process_finger(None, "Kötü okuma: " + error_text(code))
                    else:
                        code, page, _score = sensor.search(1)
                        process_finger(page if code == OK else None)
                    _wait_finger(False, 5)           # parmak kalkana kadar bekle
            time.sleep(0.05 if finger else 0.15)
        except FingerprintError as e:
            print("[SENSOR] Hata:", e)
            time.sleep(1)


# ------------------------------------------------------------------ kayit (enroll)
def _free_finger_id(student):
    if student["finger_id"] is not None:
        return student["finger_id"]
    used = {r["finger_id"] for r in db.query("SELECT finger_id FROM students WHERE finger_id IS NOT NULL")}
    capacity = sensor.capacity if sensor else 1000
    for i in range(1, capacity):
        if i not in used:
            return i
    raise RuntimeError("Sensör hafızası dolu")


def _enroll_on_sensor(student, page):
    """Iki kez parmak oku, modeli olustur, sensore kaydet, sablonu dondur."""
    from fingerprint import OK, error_text
    st = enroll_state
    for step, buf in ((1, 1), (2, 2)):
        st["message"] = ("1/2: Parmağını sensöre koy" if step == 1
                         else "2/2: AYNI parmağı tekrar koy")
        if not _wait_finger(True, 20):
            raise RuntimeError("Süre doldu, parmak konmadı")
        code = sensor.image_to_template(buf)
        if code != OK:
            raise RuntimeError(error_text(code))
        if step == 1:
            code, other, _ = sensor.search(1)
            if code == OK and other != student["finger_id"]:
                raise RuntimeError("Bu parmak izi zaten kayıtlı (#%d)" % other)
            st["message"] = "Parmağını kaldır"
            _wait_finger(False, 10)
            time.sleep(0.5)
    code = sensor.create_model()
    if code != OK:
        raise RuntimeError("İki okuma birbirini tutmadı, tekrar dene")
    code = sensor.store(page, 1)
    if code != OK:
        raise RuntimeError(error_text(code))
    try:
        return sensor.download_template(1)
    except Exception:  # noqa: BLE001  (sablon indirmek opsiyonel)
        return None


def _enroll_worker(student_id):
    st = enroll_state
    student = db.query("SELECT * FROM students WHERE id = ?", (student_id,), one=True)
    try:
        page = _free_finger_id(student)
        if config.SIMULATE:
            time.sleep(1)
            template = b"SIMULASYON"
        else:
            with sensor_lock:
                try:
                    template = _enroll_on_sensor(student, page)
                finally:
                    _wait_finger(False, 10)   # parmak kalkmadan okuma dongusune donme
        db.execute("UPDATE students SET finger_id = ?, template = ? WHERE id = ?",
                   (page, template, student_id))
        st.update(message="Kayıt tamamlandı! Parmak izi #%d" % page, ok=True)
        hardware.success()
    except Exception as e:  # noqa: BLE001
        st.update(message="HATA: %s" % e, ok=False)
        hardware.failure()
    finally:
        st.update(active=False, done=True)


def start_enroll(student_id):
    if enroll_state["active"]:
        return False
    enroll_state.update(active=True, student_id=student_id, done=False, ok=False,
                        message="Hazırlanıyor...")
    threading.Thread(target=_enroll_worker, args=(student_id,), daemon=True).start()
    return True


def delete_finger(finger_id):
    if sensor and finger_id is not None:
        with sensor_lock:
            sensor.delete(finger_id)


# ------------------------------------------------------------------ baslat
def start():
    global sensor
    if config.SIMULATE:
        print("[SENSOR] Simulasyon modu: panelden 'parmak okut' butonunu kullan")
        return
    from fingerprint import Fingerprint
    sensor = Fingerprint(config.SERIAL_PORT, config.SERIAL_BAUD)
    print("[SENSOR] Baglandi. Kapasite: %d, kayitli sablon: %d"
          % (sensor.capacity, sensor.template_count()))
    threading.Thread(target=scanner_loop, daemon=True).start()
