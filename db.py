"""SQLite veritabani: tablolar ve kucuk yardimci fonksiyonlar."""
import sqlite3

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_no  TEXT UNIQUE NOT NULL,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    phone       TEXT,
    finger_id   INTEGER UNIQUE,          -- sensor hafizasindaki sayfa no
    template    BLOB,                    -- parmak izi sablonu (sensorden indirilen)
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS courses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT UNIQUE NOT NULL,
    name        TEXT NOT NULL,
    weekday     INTEGER NOT NULL,        -- 0=Pazartesi ... 6=Pazar
    start_time  TEXT NOT NULL,           -- "09:00"
    end_time    TEXT NOT NULL            -- "10:50"
);
CREATE TABLE IF NOT EXISTS enrollments (
    student_id  INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    PRIMARY KEY (student_id, course_id)
);
CREATE TABLE IF NOT EXISTS attempts (        -- HER okutma buraya yazilir (log)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL,
    student_id  INTEGER REFERENCES students(id) ON DELETE SET NULL,
    course_id   INTEGER REFERENCES courses(id) ON DELETE SET NULL,
    result      TEXT NOT NULL,           -- BASARILI / BASARISIZ
    reason      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attendance (      -- sadece gecerli yoklamalar
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL,
    day         TEXT NOT NULL,           -- "2026-10-05"
    student_id  INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    UNIQUE (day, student_id, course_id)
);
"""


def connect():
    con = sqlite3.connect(config.DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init():
    with connect() as con:
        con.executescript(SCHEMA)


def query(sql, args=(), one=False):
    with connect() as con:
        rows = con.execute(sql, args).fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    with connect() as con:
        cur = con.execute(sql, args)
        return cur.lastrowid
