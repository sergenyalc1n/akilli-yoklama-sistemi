"""Akilli Yoklama - Web uygulamasi (Flask).

Calistirma:   python3 app.py              (Raspberry Pi'de)
Simulasyon:   SIMULATE=1 python3 app.py   (bilgisayarda, donanimsiz)
Tarayici:     http://<pi-ip-adresi>:5000
"""
import functools
import re

from flask import (Flask, Response, flash, jsonify, redirect, render_template,
                   request, session, url_for)

import attendance
import config
import db
import hardware
import ntp_time
import reports

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
DAYS_TR = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
app.jinja_env.globals.update(DAYS=DAYS_TR, SIMULATE=config.SIMULATE)


def login_required(view):
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


# ------------------------------------------------------------------ giris
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if (request.form.get("user") == config.ADMIN_USER
                and request.form.get("password") == config.ADMIN_PASSWORD):
            session["admin"] = True
            return redirect(request.args.get("next") or url_for("index"))
        flash("Kullanıcı adı veya şifre yanlış", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ------------------------------------------------------------------ ana sayfa
@app.route("/")
@login_required
def index():
    now = ntp_time.now()
    stats = {
        "students": db.query("SELECT COUNT(*) n FROM students", one=True)["n"],
        "courses": db.query("SELECT COUNT(*) n FROM courses", one=True)["n"],
        "today": db.query("SELECT COUNT(*) n FROM attendance WHERE day = ?",
                          (now.strftime("%Y-%m-%d"),), one=True)["n"],
    }
    students = db.query("SELECT * FROM students WHERE finger_id IS NOT NULL ORDER BY name")
    return render_template("index.html", now=now, active=attendance.active_courses(now),
                           recent=list(attendance.recent), stats=stats, ntp=ntp_time.state,
                           students=students)


@app.route("/api/recent")
@login_required
def api_recent():
    return jsonify(now=ntp_time.now().strftime("%d.%m.%Y %H:%M:%S"),
                   recent=list(attendance.recent))


@app.route("/sim/scan", methods=["POST"])
@login_required
def sim_scan():
    """Sadece simulasyon: sensore parmak basilmis gibi davranir."""
    if not config.SIMULATE:
        return "Simülasyon kapalı", 400
    fid = request.form.get("finger_id", "")
    result = attendance.process_finger(int(fid) if fid else None)
    flash("Simülasyon okutma sonucu: " + result, "ok" if result == "BASARILI" else "error")
    return redirect(url_for("index"))


# ------------------------------------------------------------------ ogrenciler
@app.route("/students")
@login_required
def students():
    rows = db.query("""SELECT s.*, GROUP_CONCAT(c.code, ', ') AS course_codes
                       FROM students s
                       LEFT JOIN enrollments e ON e.student_id = s.id
                       LEFT JOIN courses c ON c.id = e.course_id
                       GROUP BY s.id ORDER BY s.name""")
    return render_template("students.html", students=rows)


def _student_form_valid(f):
    if not f.get("student_no") or not f.get("name"):
        return "Öğrenci no ve ad soyad zorunlu"
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", f.get("email", "")):
        return "Geçerli bir e-posta yaz"
    return None


@app.route("/students/new", methods=["GET", "POST"])
@app.route("/students/<int:sid>/edit", methods=["GET", "POST"])
@login_required
def student_form(sid=None):
    student = db.query("SELECT * FROM students WHERE id = ?", (sid,), one=True) if sid else None
    courses = db.query("SELECT * FROM courses ORDER BY code")
    selected = {r["course_id"] for r in
                db.query("SELECT course_id FROM enrollments WHERE student_id = ?", (sid,))} if sid else set()
    if request.method == "POST":
        f = request.form
        error = _student_form_valid(f)
        if error:
            flash(error, "error")
        else:
            values = (f["student_no"].strip(), f["name"].strip(), f["email"].strip(), f.get("phone", "").strip())
            try:
                if sid:
                    db.execute("UPDATE students SET student_no=?, name=?, email=?, phone=? WHERE id=?",
                               values + (sid,))
                else:
                    sid = db.execute("INSERT INTO students (student_no, name, email, phone, created_at) "
                                     "VALUES (?,?,?,?,?)",
                                     values + (ntp_time.now().strftime("%Y-%m-%d %H:%M:%S"),))
            except Exception:  # noqa: BLE001
                flash("Bu öğrenci numarası zaten kayıtlı", "error")
                return render_template("student_form.html", student=student, courses=courses,
                                       selected=selected)
            db.execute("DELETE FROM enrollments WHERE student_id = ?", (sid,))
            for cid in f.getlist("courses"):
                db.execute("INSERT INTO enrollments (student_id, course_id) VALUES (?,?)", (sid, int(cid)))
            flash("Öğrenci kaydedildi. Şimdi parmak izini kaydet.", "ok")
            return redirect(url_for("enroll_page", sid=sid))
    return render_template("student_form.html", student=student, courses=courses, selected=selected)


@app.route("/students/<int:sid>/delete", methods=["POST"])
@login_required
def student_delete(sid):
    s = db.query("SELECT * FROM students WHERE id = ?", (sid,), one=True)
    if s:
        attendance.delete_finger(s["finger_id"])
        db.execute("DELETE FROM students WHERE id = ?", (sid,))
        flash("%s silindi" % s["name"], "ok")
    return redirect(url_for("students"))


@app.route("/students/<int:sid>/enroll")
@login_required
def enroll_page(sid):
    s = db.query("SELECT * FROM students WHERE id = ?", (sid,), one=True)
    return render_template("enroll.html", student=s)


@app.route("/api/enroll/<int:sid>", methods=["POST"])
@login_required
def api_enroll(sid):
    return jsonify(started=attendance.start_enroll(sid))


@app.route("/api/enroll/status")
@login_required
def api_enroll_status():
    return jsonify(attendance.enroll_state)


# ------------------------------------------------------------------ dersler
@app.route("/courses", methods=["GET", "POST"])
@login_required
def courses():
    if request.method == "POST":
        f = request.form
        if f["start_time"] >= f["end_time"]:
            flash("Bitiş saati başlangıçtan sonra olmalı", "error")
        else:
            try:
                db.execute("INSERT INTO courses (code, name, weekday, start_time, end_time) VALUES (?,?,?,?,?)",
                           (f["code"].strip(), f["name"].strip(), int(f["weekday"]),
                            f["start_time"], f["end_time"]))
                flash("Ders eklendi", "ok")
            except Exception:  # noqa: BLE001
                flash("Bu ders kodu zaten var", "error")
        return redirect(url_for("courses"))
    rows = db.query("""SELECT c.*, COUNT(e.student_id) AS n FROM courses c
                       LEFT JOIN enrollments e ON e.course_id = c.id
                       GROUP BY c.id ORDER BY c.weekday, c.start_time""")
    return render_template("courses.html", courses=rows)


@app.route("/courses/<int:cid>/delete", methods=["POST"])
@login_required
def course_delete(cid):
    db.execute("DELETE FROM courses WHERE id = ?", (cid,))
    flash("Ders silindi", "ok")
    return redirect(url_for("courses"))


# ------------------------------------------------------------------ kayitlar / raporlar
def _filters():
    a = request.args
    return dict(course_id=a.get("course") or None, date_from=a.get("from") or None,
                date_to=a.get("to") or None, result=a.get("result") or None)


@app.route("/logs")
@login_required
def logs():
    rows = reports.fetch(**_filters())
    courses = db.query("SELECT * FROM courses ORDER BY code")
    return render_template("logs.html", rows=rows[:500], total=len(rows), courses=courses,
                           args=request.args)


@app.route("/logs/export/<fmt>")
@login_required
def export(fmt):
    rows = reports.fetch(**_filters())
    stamp = ntp_time.now().strftime("%Y%m%d_%H%M")
    if fmt == "csv":
        data, mime, ext = reports.to_csv(rows), "text/csv", "csv"
    elif fmt == "xlsx":
        data, ext = reports.to_excel(rows), "xlsx"
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif fmt == "pdf":
        data, mime, ext = reports.to_pdf(rows, "Yoklama Raporu - " + stamp), "application/pdf", "pdf"
    else:
        return "Bilinmeyen format", 404
    return Response(data, mimetype=mime, headers={
        "Content-Disposition": "attachment; filename=yoklama_%s.%s" % (stamp, ext)})


# ------------------------------------------------------------------ NTP
@app.route("/time", methods=["GET", "POST"])
@login_required
def time_page():
    if request.method == "POST":
        ok = ntp_time.sync()
        flash(ntp_time.state["message"], "ok" if ok else "error")
        return redirect(url_for("time_page"))
    return render_template("time.html", ntp=ntp_time.state, now=ntp_time.now(),
                           servers=config.NTP_SERVERS)


# ------------------------------------------------------------------ baslat
def main():
    db.init()
    hardware.init()
    hardware.ready_blink()
    ntp_time.start_background()
    attendance.start()
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)


if __name__ == "__main__":
    main()
