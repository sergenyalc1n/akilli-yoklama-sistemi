"""Rapor ciktilari: CSV, Excel (.xlsx), PDF (Gereksinim 5)."""
import csv
import io
import os

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import config
import db

COLUMNS = ["Tarih/Saat", "Öğrenci No", "Ad Soyad", "Ders", "Sonuç", "Açıklama"]


def fetch(course_id=None, date_from=None, date_to=None, result=None):
    sql = """SELECT a.ts, s.student_no, s.name, c.code, a.result, a.reason
             FROM attempts a
             LEFT JOIN students s ON s.id = a.student_id
             LEFT JOIN courses  c ON c.id = a.course_id WHERE 1=1"""
    args = []
    if course_id:
        sql += " AND a.course_id = ?"; args.append(course_id)
    if date_from:
        sql += " AND a.ts >= ?"; args.append(date_from + " 00:00:00")
    if date_to:
        sql += " AND a.ts <= ?"; args.append(date_to + " 23:59:59")
    if result:
        sql += " AND a.result = ?"; args.append(result)
    sql += " ORDER BY a.ts DESC"
    return [[r[0], r[1] or "-", r[2] or "Tanınmayan parmak", r[3] or "-", r[4], r[5]]
            for r in db.query(sql, args)]


def to_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")      # Turkce Excel ; bekler
    w.writerow(COLUMNS)
    w.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")   # BOM: Excel Turkce harfleri dogru acsin


def to_excel(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "Yoklama"
    ws.append(COLUMNS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E79")
    for r in rows:
        ws.append(r)
    for col, width in zip("ABCDEF", (20, 12, 24, 10, 12, 40)):
        ws.column_dimensions[col].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_pdf(rows, title):
    font = "Helvetica"
    if os.path.exists(config.PDF_FONT):          # Turkce karakterler icin
        pdfmetrics.registerFont(TTFont("DejaVu", config.PDF_FONT))
        font = "DejaVu"
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=30, rightMargin=30)
    styles = getSampleStyleSheet()
    styles["Title"].fontName = font
    styles["Normal"].fontName = font
    table = Table([COLUMNS] + rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
    ]))
    story = [Paragraph(title, styles["Title"]),
             Paragraph("Toplam kayıt: %d" % len(rows), styles["Normal"]),
             Spacer(1, 10), table]
    doc.build(story)
    return buf.getvalue()
