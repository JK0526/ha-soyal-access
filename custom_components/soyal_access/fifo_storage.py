"""SQLite history shared by SOYAL FIFO observations and accepted HA controls."""

import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

_EVENT_COLUMNS = """id, node_id, received_at, event_code, event_time_local, event_type,
                          port, user_address, source, ha_user_id, ha_user_name"""


def _event(row: sqlite3.Row) -> dict:
    """Expose a stored row, classifying invalid PINs saved by older versions."""
    event = dict(row)
    event_code = event.pop("event_code")
    if event_code == 0x01 and event["event_type"] == "unknown_event":
        event["event_type"] = "invalid_user_pin"
    return event


class FifoStorage:
    """Persist events in the existing entry-local integration database."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.path)

    def initialize(self):
        with closing(self._connect()) as db, db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS access_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    received_at TEXT NOT NULL,
                    node_id INTEGER NOT NULL,
                    event_code INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    event_time_local TEXT,
                    port INTEGER NOT NULL,
                    user_address INTEGER NOT NULL,
                    raw_frame_hex TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'soyal',
                    ha_user_id TEXT DEFAULT NULL,
                    ha_user_name TEXT DEFAULT NULL
                )"""
            )

            columns = {row[1] for row in db.execute("PRAGMA table_info(access_events)")}
            for name, definition in (
                ("source", "TEXT NOT NULL DEFAULT 'soyal'"),
                ("ha_user_id", "TEXT DEFAULT NULL"),
                ("ha_user_name", "TEXT DEFAULT NULL"),
            ):
                if name not in columns:
                    db.execute(
                        f"ALTER TABLE access_events ADD COLUMN {name} {definition}"
                    )

    def save_event(self, event: dict, received_at: str):
        with closing(self._connect()) as db, db:
            db.execute(
                """INSERT INTO access_events (
                    received_at, node_id, event_code, event_type,
                    event_time_local, port, user_address, raw_frame_hex
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    received_at,
                    event["node_id"],
                    event["event_code"],
                    event["event_type"],
                    event["event_time_local"],
                    event["port"],
                    event["user_address"],
                    event["raw_frame_hex"],
                ),
            )

    def save_ha_event(
        self,
        node_id,
        event_type,
        received_at,
        event_time_local,
        ha_user_id,
        ha_user_name,
    ):
        """Append one accepted HA command; -1/empty packet are non-SOYAL sentinels."""
        with closing(self._connect()) as db, db:
            db.execute(
                """INSERT INTO access_events (
                    received_at, node_id, event_code, event_type,
                    event_time_local, port, user_address, raw_frame_hex,
                    source, ha_user_id, ha_user_name
                ) VALUES (?, ?, -1, ?, ?, -1, -1, '', 'ha', ?, ?)""",
                (
                    received_at,
                    node_id,
                    event_type,
                    event_time_local,
                    ha_user_id,
                    ha_user_name,
                ),
            )

    def _connect_read_only(self):
        db = sqlite3.connect(f"{self.path.resolve().as_uri()}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        return db

    def query_history(
        self,
        node_id: int,
        start_date: str,
        end_date: str,
        user_address: int | None,
        limit: int,
        to_local: Callable[[str], str],
    ) -> tuple[int, list[dict]]:
        """Read the matching total and newest rows for an inclusive date range.

        Events without a valid controller clock fall back to the time HA
        received them, converted by to_local. Nothing is written.
        """
        if not self.path.exists():
            return 0, []
        where = "node_id = ? AND substr(local_time, 1, 10) BETWEEN ? AND ?"
        params = [node_id, start_date, end_date]
        if user_address is not None:
            where += " AND user_address = ?"
            params.append(user_address)
        source = """(SELECT *, COALESCE(event_time_local, to_local(received_at))
                     AS local_time FROM access_events)"""
        with closing(self._connect_read_only()) as db:
            db.create_function("to_local", 1, to_local, deterministic=True)
            db.execute("BEGIN")
            total = db.execute(
                f"SELECT COUNT(*) FROM {source} WHERE {where}", params
            ).fetchone()[0]
            rows = db.execute(
                f"""SELECT {_EVENT_COLUMNS}, substr(local_time, 1, 19) AS local_time
                    FROM {source} WHERE {where}
                    ORDER BY substr(local_time, 1, 19) DESC, id DESC LIMIT ?""",
                (*params, limit),
            ).fetchall()
            return total, [_event(row) for row in rows]

    def read_user_addresses(self, node_id: int) -> list[int]:
        """List the addresses that identified a person on this node."""
        if not self.path.exists():
            return []
        with closing(self._connect_read_only()) as db:
            return [
                row[0]
                for row in db.execute(
                    """SELECT DISTINCT user_address FROM access_events
                       WHERE node_id = ? AND source = 'soyal'
                         AND event_type IN ('card_access', 'pin_access')
                         AND user_address BETWEEN 0 AND 65534
                       ORDER BY user_address""",
                    (node_id,),
                )
            ]

    def read_history(self, node_id):
        """Read a consistent count and latest rows without creating a database."""
        if not self.path.exists():
            return 0, []
        with closing(self._connect_read_only()) as db:
            db.execute("BEGIN")
            count = db.execute(
                "SELECT COUNT(*) FROM access_events WHERE node_id = ?", (node_id,)
            ).fetchone()[0]
            rows = db.execute(
                f"""SELECT {_EVENT_COLUMNS}
                   FROM access_events WHERE node_id = ? ORDER BY id DESC LIMIT 100""",
                (node_id,),
            ).fetchall()
            return count, [_event(row) for row in rows]
