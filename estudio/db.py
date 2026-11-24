"""Almacenamiento local en SQLite.

Los datos viven en %APPDATA%/EstudioEnfocado/estudio.db, así sobreviven a
actualizaciones de la app y no se suben nunca al repositorio.
"""

import os
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

PALETTE = [
    "#5B8DEF", "#F2994A", "#27AE60", "#EB5757", "#9B51E0",
    "#2D9CDB", "#F2C94C", "#56CCF2", "#BB6BD9", "#6FCF97",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    color       TEXT NOT NULL,
    archived    INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS goals (
    id          INTEGER PRIMARY KEY,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id),
    title       TEXT NOT NULL,
    done        INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    done_at     TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    id              INTEGER PRIMARY KEY,
    subject_id      INTEGER NOT NULL REFERENCES subjects(id),
    goal_id         INTEGER REFERENCES goals(id),
    started_at      TEXT NOT NULL,
    ended_at        TEXT,
    active_seconds  INTEGER NOT NULL DEFAULT 0,
    left_off        TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS distractions (
    id          INTEGER PRIMARY KEY,
    session_id  INTEGER NOT NULL REFERENCES sessions(id),
    name        TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    seconds     INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS distraction_rules (
    id        INTEGER PRIMARY KEY,
    name      TEXT NOT NULL,
    keywords  TEXT NOT NULL,
    enabled   INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_sessions_started ON sessions(started_at);
CREATE INDEX IF NOT EXISTS idx_goals_subject ON goals(subject_id);
CREATE INDEX IF NOT EXISTS idx_distractions_started ON distractions(started_at);
"""

# Reglas iniciales: (nombre, palabras clave separadas por coma, activada).
# Se buscan en el título de la ventana activa y en el nombre del programa.
DEFAULT_RULES = [
    ("TikTok", "tiktok", True),
    ("Instagram", "instagram", True),
    ("Facebook", "facebook", True),
    ("WhatsApp", "whatsapp", True),
    ("YouTube", "youtube", False),
    ("X / Twitter", "twitter, / x", False),
    ("Reddit", "reddit", False),
    ("Netflix", "netflix", False),
    ("Discord", "discord", False),
]


def default_db_path() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    folder = Path(base) / "EstudioEnfocado"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "estudio.db"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path=None):
        self.path = str(path or default_db_path())
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()
        self.recover_open_sessions()

    def _migrate(self):
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(sessions)")}
        if "focus" not in cols:
            self.conn.execute("ALTER TABLE sessions ADD COLUMN focus INTEGER")
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(subjects)")}
        if "weekly_minutes" not in cols:
            self.conn.execute("ALTER TABLE subjects ADD COLUMN weekly_minutes INTEGER")
        cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(goals)")}
        if "estimate_minutes" not in cols:
            self.conn.execute("ALTER TABLE goals ADD COLUMN estimate_minutes INTEGER")
        if self.get_setting("rules_seeded") is None:
            self.conn.executemany(
                "INSERT INTO distraction_rules(name, keywords, enabled) VALUES(?, ?, ?)",
                [(n, k, int(e)) for n, k, e in DEFAULT_RULES],
            )
            self.set_setting("rules_seeded", 1)

    def flag(self, key, default=True):
        return self.get_setting(key, "1" if default else "0") == "1"

    # ------------------------------------------------------------ ajustes
    def get_setting(self, key, default=None):
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        self.conn.commit()

    # ------------------------------------------------------------ materias
    def subjects(self, include_archived=False):
        sql = """
            SELECT s.*, COALESCE(SUM(se.active_seconds), 0) AS total_seconds
            FROM subjects s LEFT JOIN sessions se ON se.subject_id = s.id
            {where}
            GROUP BY s.id ORDER BY s.archived, s.name COLLATE NOCASE
        """.format(where="" if include_archived else "WHERE s.archived = 0")
        return self.conn.execute(sql).fetchall()

    def subject(self, subject_id):
        return self.conn.execute("SELECT * FROM subjects WHERE id=?", (subject_id,)).fetchone()

    def next_color(self):
        used = {r["color"] for r in self.conn.execute("SELECT color FROM subjects")}
        for color in PALETTE:
            if color not in used:
                return color
        return PALETTE[len(used) % len(PALETTE)]

    def add_subject(self, name, color=None):
        cur = self.conn.execute(
            "INSERT INTO subjects(name, color, created_at) VALUES(?, ?, ?)",
            (name.strip(), color or self.next_color(), _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def set_weekly_goal(self, subject_id, minutes):
        self.conn.execute("UPDATE subjects SET weekly_minutes=? WHERE id=?",
                          (minutes or None, subject_id))
        self.conn.commit()

    def update_subject(self, subject_id, name=None, color=None, archived=None):
        fields, values = [], []
        if name is not None:
            fields.append("name=?"); values.append(name.strip())
        if color is not None:
            fields.append("color=?"); values.append(color)
        if archived is not None:
            fields.append("archived=?"); values.append(int(archived))
        if not fields:
            return
        values.append(subject_id)
        self.conn.execute(f"UPDATE subjects SET {', '.join(fields)} WHERE id=?", values)
        self.conn.commit()

    # ------------------------------------------------------------ metas
    def goals(self, subject_id=None, include_done=False):
        where, params = [], []
        if subject_id is not None:
            where.append("g.subject_id = ?"); params.append(subject_id)
        if not include_done:
            where.append("g.done = 0")
        sql = f"""
            SELECT g.*, s.name AS subject_name, s.color AS subject_color,
                   COALESCE(SUM(se.active_seconds), 0) AS total_seconds,
                   COUNT(se.id) AS session_count
            FROM goals g
            JOIN subjects s ON s.id = g.subject_id
            LEFT JOIN sessions se ON se.goal_id = g.id
            {"WHERE " + " AND ".join(where) if where else ""}
            GROUP BY g.id
            ORDER BY g.done, g.created_at DESC
        """
        return self.conn.execute(sql, params).fetchall()

    def goal(self, goal_id):
        return self.conn.execute("SELECT * FROM goals WHERE id=?", (goal_id,)).fetchone()

    def add_goal(self, subject_id, title, estimate_minutes=None):
        cur = self.conn.execute(
            "INSERT INTO goals(subject_id, title, created_at, estimate_minutes) VALUES(?, ?, ?, ?)",
            (subject_id, title.strip(), _now(), estimate_minutes or None),
        )
        self.conn.commit()
        return cur.lastrowid

    def set_goal_estimate(self, goal_id, minutes):
        self.conn.execute("UPDATE goals SET estimate_minutes=? WHERE id=?",
                          (minutes or None, goal_id))
        self.conn.commit()

    def goal_seconds(self, goal_id):
        row = self.conn.execute(
            "SELECT COALESCE(SUM(active_seconds),0) AS t FROM sessions WHERE goal_id=?",
            (goal_id,),
        ).fetchone()
        return row["t"]

    def estimate_accuracy(self):
        """Promedio de (tiempo real / estimado) en metas completadas con estimación."""
        rows = self.conn.execute(
            """
            SELECT g.estimate_minutes * 60 AS est, COALESCE(SUM(se.active_seconds),0) AS real
            FROM goals g LEFT JOIN sessions se ON se.goal_id = g.id
            WHERE g.done = 1 AND g.estimate_minutes IS NOT NULL
            GROUP BY g.id HAVING real > 0
            """
        ).fetchall()
        if not rows:
            return None, 0
        return sum(r["real"] / r["est"] for r in rows) / len(rows), len(rows)

    def set_goal_done(self, goal_id, done=True):
        self.conn.execute(
            "UPDATE goals SET done=?, done_at=? WHERE id=?",
            (int(done), _now() if done else None, goal_id),
        )
        self.conn.commit()

    def rename_goal(self, goal_id, title):
        self.conn.execute("UPDATE goals SET title=? WHERE id=?", (title.strip(), goal_id))
        self.conn.commit()

    def delete_goal(self, goal_id):
        # El tiempo estudiado se conserva en la materia; solo se desvincula de la meta.
        self.conn.execute("UPDATE sessions SET goal_id=NULL WHERE goal_id=?", (goal_id,))
        self.conn.execute("DELETE FROM goals WHERE id=?", (goal_id,))
        self.conn.commit()

    # ------------------------------------------------------------ sesiones
    def start_session(self, subject_id, goal_id):
        cur = self.conn.execute(
            "INSERT INTO sessions(subject_id, goal_id, started_at) VALUES(?, ?, ?)",
            (subject_id, goal_id, _now()),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_session_time(self, session_id, seconds):
        self.conn.execute(
            "UPDATE sessions SET active_seconds=? WHERE id=?", (int(seconds), session_id)
        )
        self.conn.commit()

    def finish_session(self, session_id, seconds, left_off=None, focus=None):
        self.conn.execute(
            "UPDATE sessions SET active_seconds=?, ended_at=?, left_off=?, focus=? WHERE id=?",
            (int(seconds), _now(), (left_off or "").strip() or None, focus, session_id),
        )
        self.conn.commit()

    # ------------------------------------------------------------ distracciones
    def rules(self, only_enabled=False):
        sql = "SELECT * FROM distraction_rules"
        if only_enabled:
            sql += " WHERE enabled = 1"
        return self.conn.execute(sql + " ORDER BY id").fetchall()

    def add_rule(self, name, keywords):
        self.conn.execute(
            "INSERT INTO distraction_rules(name, keywords) VALUES(?, ?)",
            (name.strip(), keywords.strip()),
        )
        self.conn.commit()

    def update_rule(self, rule_id, name=None, keywords=None, enabled=None):
        row = self.conn.execute("SELECT * FROM distraction_rules WHERE id=?", (rule_id,)).fetchone()
        if row is None:
            return
        self.conn.execute(
            "UPDATE distraction_rules SET name=?, keywords=?, enabled=? WHERE id=?",
            (
                row["name"] if name is None else name.strip(),
                row["keywords"] if keywords is None else keywords.strip(),
                row["enabled"] if enabled is None else int(enabled),
                rule_id,
            ),
        )
        self.conn.commit()

    def delete_rule(self, rule_id):
        self.conn.execute("DELETE FROM distraction_rules WHERE id=?", (rule_id,))
        self.conn.commit()

    def add_distraction(self, session_id, name, seconds):
        start = datetime.now() - timedelta(seconds=seconds)
        self.conn.execute(
            "INSERT INTO distractions(session_id, name, started_at, seconds) VALUES(?, ?, ?, ?)",
            (session_id, name, start.strftime("%Y-%m-%d %H:%M:%S"), int(round(seconds))),
        )
        self.conn.commit()

    def distraction_summary(self, start: date, end: date):
        a, b = self._day_bounds(start, end)
        row = self.conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(seconds),0) AS t FROM distractions "
            "WHERE started_at >= ? AND started_at < ?",
            (a, b),
        ).fetchone()
        return row["n"], row["t"]

    def distractions_by_name(self, start: date, end: date):
        a, b = self._day_bounds(start, end)
        return self.conn.execute(
            "SELECT name, COUNT(*) AS n, SUM(seconds) AS total_seconds FROM distractions "
            "WHERE started_at >= ? AND started_at < ? GROUP BY name ORDER BY total_seconds DESC",
            (a, b),
        ).fetchall()

    def focus_average(self, start: date, end: date):
        a, b = self._day_bounds(start, end)
        row = self.conn.execute(
            "SELECT AVG(focus) AS avg, COUNT(focus) AS n FROM sessions "
            "WHERE started_at >= ? AND started_at < ? AND focus IS NOT NULL",
            (a, b),
        ).fetchone()
        return row["avg"], row["n"]

    def recover_open_sessions(self):
        """Cierra sesiones que quedaron abiertas (p. ej. si se apagó el PC)."""
        rows = self.conn.execute(
            "SELECT id, started_at, active_seconds FROM sessions WHERE ended_at IS NULL"
        ).fetchall()
        for r in rows:
            start = datetime.strptime(r["started_at"], "%Y-%m-%d %H:%M:%S")
            end = start + timedelta(seconds=r["active_seconds"])
            self.conn.execute(
                "UPDATE sessions SET ended_at=? WHERE id=?",
                (end.strftime("%Y-%m-%d %H:%M:%S"), r["id"]),
            )
        self.conn.commit()

    def last_left_off(self, subject_id, goal_id=None):
        params = [subject_id]
        extra = ""
        if goal_id is not None:
            extra = "AND se.goal_id = ?"
            params.append(goal_id)
        return self.conn.execute(
            f"""
            SELECT se.left_off, se.started_at, g.title AS goal_title
            FROM sessions se LEFT JOIN goals g ON g.id = se.goal_id
            WHERE se.subject_id = ? {extra} AND se.left_off IS NOT NULL
            ORDER BY se.started_at DESC LIMIT 1
            """,
            params,
        ).fetchone()

    # ------------------------------------------------------------ estadísticas
    @staticmethod
    def _day_bounds(start: date, end: date):
        return (start.strftime("%Y-%m-%d 00:00:00"),
                (end + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00"))

    def total_between(self, start: date, end: date):
        a, b = self._day_bounds(start, end)
        row = self.conn.execute(
            "SELECT COALESCE(SUM(active_seconds),0) AS t, COUNT(*) AS n FROM sessions "
            "WHERE started_at >= ? AND started_at < ? AND active_seconds > 0",
            (a, b),
        ).fetchone()
        return row["t"], row["n"]

    def totals_by_subject(self, start: date, end: date):
        a, b = self._day_bounds(start, end)
        return self.conn.execute(
            """
            SELECT s.id, s.name, s.color, SUM(se.active_seconds) AS total_seconds
            FROM sessions se JOIN subjects s ON s.id = se.subject_id
            WHERE se.started_at >= ? AND se.started_at < ?
            GROUP BY s.id HAVING total_seconds > 0
            ORDER BY total_seconds DESC
            """,
            (a, b),
        ).fetchall()

    def daily_totals(self, days=7):
        today = date.today()
        start = today - timedelta(days=days - 1)
        a, b = self._day_bounds(start, today)
        rows = self.conn.execute(
            "SELECT substr(started_at,1,10) AS d, SUM(active_seconds) AS t FROM sessions "
            "WHERE started_at >= ? AND started_at < ? GROUP BY d",
            (a, b),
        ).fetchall()
        by_day = {r["d"]: r["t"] for r in rows}
        return [
            (start + timedelta(days=i),
             by_day.get((start + timedelta(days=i)).isoformat(), 0))
            for i in range(days)
        ]

    def daily_map(self, start: date, end: date):
        """{fecha: segundos} para cada día con estudio entre start y end."""
        a, b = self._day_bounds(start, end)
        rows = self.conn.execute(
            "SELECT substr(started_at,1,10) AS d, SUM(active_seconds) AS t FROM sessions "
            "WHERE started_at >= ? AND started_at < ? GROUP BY d",
            (a, b),
        ).fetchall()
        return {date.fromisoformat(r["d"]): r["t"] for r in rows if r["t"]}

    def streaks(self, min_seconds):
        """(racha actual, mejor racha, ¿hoy ya cuenta?) con días de al menos min_seconds.

        La racha actual sigue viva si ayer contó aunque hoy todavía no.
        """
        first = self.conn.execute("SELECT MIN(started_at) AS m FROM sessions").fetchone()["m"]
        today = date.today()
        if not first:
            return 0, 0, False
        start = date.fromisoformat(first[:10])
        days = {d for d, t in self.daily_map(start, today).items() if t >= min_seconds}
        best = run = 0
        d = start
        while d <= today:
            run = run + 1 if d in days else 0
            best = max(best, run)
            d += timedelta(days=1)
        today_counts = today in days
        current = 0
        d = today if today_counts else today - timedelta(days=1)
        while d in days:
            current += 1
            d -= timedelta(days=1)
        return current, best, today_counts

    def weekly_progress(self):
        """Materias con meta semanal: (fila de materia, segundos esta semana)."""
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        done = {r["id"]: r["total_seconds"] for r in self.totals_by_subject(monday, today)}
        rows = self.conn.execute(
            "SELECT * FROM subjects WHERE archived = 0 AND weekly_minutes IS NOT NULL "
            "ORDER BY name COLLATE NOCASE"
        ).fetchall()
        return [(r, done.get(r["id"], 0)) for r in rows]

    def sessions_on(self, day: date):
        a, b = self._day_bounds(day, day)
        return self.conn.execute(
            """
            SELECT se.*, s.name AS subject_name, s.color AS subject_color,
                   g.title AS goal_title,
                   (SELECT COUNT(*) FROM distractions d WHERE d.session_id = se.id)
                       AS distraction_count
            FROM sessions se
            JOIN subjects s ON s.id = se.subject_id
            LEFT JOIN goals g ON g.id = se.goal_id
            WHERE se.started_at >= ? AND se.started_at < ? AND se.active_seconds > 0
            ORDER BY se.started_at DESC
            """,
            (a, b),
        ).fetchall()

    def close(self):
        self.conn.close()
