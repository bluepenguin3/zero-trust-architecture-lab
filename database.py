
import json
import logging
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "zta_events.db"
AUDIT_LOG_PATH = BASE_DIR / "zta_audit.jsonl"

logger = logging.getLogger(__name__)

# Security detection configuration
DENIAL_THRESHOLD = 5
DETECTION_WINDOW_MINUTES = 2
ALERT_COOLDOWN_MINUTES = 2


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS security_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL DEFAULT (
                    strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                ),
                username TEXT NOT NULL,
                event_type TEXT NOT NULL,
                resource TEXT NOT NULL,
                outcome TEXT NOT NULL,
                details TEXT
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_security_event_detection
            ON security_events(username, event_type, timestamp)
        """)


def _insert_event(username, event_type, resource, outcome, details=None):
    """Insert an event into SQLite and return its stored record."""

    with get_connection() as connection:
        cursor = connection.execute("""
            INSERT INTO security_events
                (username, event_type, resource, outcome, details)
            VALUES (?, ?, ?, ?, ?)
        """, (username, event_type, resource, outcome, details))

        row = connection.execute("""
            SELECT id, timestamp, username, event_type,
                   resource, outcome, details
            FROM security_events
            WHERE id = ?
        """, (cursor.lastrowid,)).fetchone()

        return dict(row)


def _export_event(event):
    """Append an event to the structured JSONL audit log."""

    try:
        with AUDIT_LOG_PATH.open("a", encoding="utf-8") as logfile:
            logfile.write(
                json.dumps(event, ensure_ascii=False) + "\n"
            )

    except OSError:
        logger.exception("Failed to export security event to JSON log")


def _check_repeated_access_denials(username):
    """Detect five or more denied attempts within two minutes."""

    alert_prefix = "ALERT_REPEATED_ACCESS_DENIED:"

    with get_connection() as connection:

        count = connection.execute("""
            SELECT COUNT(*)
            FROM security_events
            WHERE username = ?
              AND event_type = 'ACCESS_DENIED'
              AND julianday(timestamp) >=
                  julianday('now', '-2 minutes')
        """, (username,)).fetchone()[0]

        if count < DENIAL_THRESHOLD:
            return None

        # Prevent duplicate alerts during the cooldown period.
        previous_alert = connection.execute("""
            SELECT id
            FROM security_events
            WHERE username = ?
              AND event_type = 'SECURITY_ALERT'
              AND details LIKE ?
              AND julianday(timestamp) >=
                  julianday('now', '-2 minutes')
            LIMIT 1
        """, (username, alert_prefix + "%")).fetchone()

        if previous_alert:
            return None

        details = (
            f"{alert_prefix} "
            f"{count} denied access attempts detected "
            f"within {DETECTION_WINDOW_MINUTES} minutes."
        )

        cursor = connection.execute("""
            INSERT INTO security_events
                (username, event_type, resource, outcome, details)
            VALUES (?, ?, ?, ?, ?)
        """, (
            username,
            "SECURITY_ALERT",
            "/security-monitoring",
            "ALERT",
            details
        ))

        row = connection.execute("""
            SELECT id, timestamp, username, event_type,
                   resource, outcome, details
            FROM security_events
            WHERE id = ?
        """, (cursor.lastrowid,)).fetchone()

        return dict(row)


def log_event(username, event_type, resource, outcome, details=None):
    """Store events, export JSONL and evaluate detection rules."""

    event = _insert_event(
        username,
        event_type,
        resource,
        outcome,
        details
    )

    # Export the original event.
    _export_event(event)

    # Evaluate the repeated-denial detection rule.
    if event_type == "ACCESS_DENIED":
        alert = _check_repeated_access_denials(username)

        if alert:
            _export_event(alert)
            logger.warning(
                "Security alert generated for user: %s",
                username
            )


def get_recent_events(limit=50):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT id, timestamp, username, event_type,
                   resource, outcome, details
            FROM security_events
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(row) for row in rows]


if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized: {DATABASE_PATH}")
