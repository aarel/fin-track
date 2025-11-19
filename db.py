import datetime
import sqlite3

from flask import current_app, g


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(
            current_app.config['DATABASE'],
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(exception=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            description TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL
            , transaction_type TEXT NOT NULL DEFAULT 'expense'
        );
        CREATE TABLE IF NOT EXISTS import_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            logged_at TEXT NOT NULL,
            status TEXT NOT NULL,
            rows_processed INTEGER NOT NULL,
            rows_inserted INTEGER NOT NULL,
            rows_skipped INTEGER NOT NULL,
            message TEXT
        );
        """
    )
    existing_cols = {row["name"] for row in db.execute("PRAGMA table_info(transactions)").fetchall()}
    if "transaction_type" not in existing_cols:
        db.execute("ALTER TABLE transactions ADD COLUMN transaction_type TEXT NOT NULL DEFAULT 'expense'")
    db.commit()


def log_import_event(db, status, rows_processed, rows_inserted, rows_skipped, message):
    db.execute(
        """
        INSERT INTO import_logs (logged_at, status, rows_processed, rows_inserted, rows_skipped, message)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.datetime.utcnow().isoformat(),
            status,
            rows_processed,
            rows_inserted,
            rows_skipped,
            message,
        ),
    )
