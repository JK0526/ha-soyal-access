"""Keep access history across a removed integration or a new HA host.

Every entry owns one database named after its entry ID. HA leaves it in place
when the entry is removed, so a new entry can take it over. Nothing here
deletes or overwrites a database. All functions block and run in the executor.
"""

import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

from .const import (
    CONF_USER_NAMES,
    MAX_NODE_ID,
    MAX_USER_ADDRESS,
    MIN_NODE_ID,
)
from .fifo_storage import FifoStorage

FOLDER = "soyal_access_fifo"
SUFFIX = ".sqlite3"
BACKUP_FORMAT = 1
MANIFEST = "backup.json"
DATABASE = "history.sqlite3"
MAX_MANIFEST_SIZE = 1024 * 1024
MAX_DATABASE_SIZE = 1024 * 1024 * 1024
COLUMNS = (
    "received_at, node_id, event_code, event_type, event_time_local, port, "
    "user_address, raw_frame_hex, source, ha_user_id, ha_user_name"
)


class InvalidBackup(ValueError):
    """The uploaded file is not a backup made by this integration."""


class WrongStation(ValueError):
    """The backup belongs to another station than the one entered."""

    def __init__(self, station: int):
        super().__init__(station)
        self.station = station


def _backup_prefix(file: zipfile.ZipFile) -> str:
    """Find the backup, also when macOS zipped the unpacked folder again."""
    found = [
        name.removesuffix(MANIFEST)
        for name in file.namelist()
        if name.rpartition("/")[2] == MANIFEST and not name.startswith("__MACOSX/")
    ]
    if len(found) != 1:
        raise InvalidBackup
    return found[0]


def _open_existing(path: Path) -> sqlite3.Connection:
    """Open without ever creating a file. Also finishes an interrupted write."""
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=rw", uri=True)


def _valid_names(value) -> dict[str, str]:
    """Keep only well-formed address and name pairs from a JSON file."""
    if not isinstance(value, dict):
        return {}
    return {
        address: name.strip()
        for address, name in value.items()
        if re.fullmatch(r"\d{1,5}", address)
        and int(address) <= MAX_USER_ADDRESS
        and isinstance(name, str)
        and name.strip()
    }


def _details_path(database: Path) -> Path:
    return database.with_suffix(".json")


def save_details(database: Path, title: str, user_names: dict) -> None:
    """Remember what HA forgets with the entry, next to the kept database."""
    if database.exists():
        _details_path(database).write_text(
            json.dumps(
                {"title": title, CONF_USER_NAMES: user_names}, ensure_ascii=False
            ),
            encoding="utf-8",
        )


def _read_details(database: Path) -> dict:
    try:
        details = json.loads(_details_path(database).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return details if isinstance(details, dict) else {}


def find_unused(folder: Path, used: set[str], node_id: int) -> list[dict]:
    """List databases of removed entries with events of this station, newest first."""
    found = []
    for path in folder.glob(f"*{SUFFIX}"):
        if path.stem in used:
            continue
        try:
            with closing(_open_existing(path)) as db:
                count, last = db.execute(
                    """SELECT COUNT(*), MAX(COALESCE(event_time_local, received_at))
                       FROM access_events WHERE node_id = ?""",
                    (node_id,),
                ).fetchone()
        except sqlite3.Error:
            continue
        if count:
            details = _read_details(path)
            found.append(
                {
                    "file": path.name,
                    "count": count,
                    "last": last[:16].replace("T", " "),
                    "title": str(details.get("title") or ""),
                    "user_names": _valid_names(details.get(CONF_USER_NAMES)),
                }
            )
    return sorted(found, key=lambda item: item["last"], reverse=True)


def adopt(folder: Path, name: str, target: Path) -> None:
    """Rename an unused database for its new entry. Raises instead of replacing."""
    source = folder / Path(name).name
    if target.exists():
        raise FileExistsError(target)
    with closing(_open_existing(source)) as db:
        # Reading settles a journal left by a crash: it is tied to the old name.
        db.execute("SELECT COUNT(*) FROM access_events").fetchone()
    source.rename(target)
    _details_path(source).unlink(missing_ok=True)


def create_backup(storage: FifoStorage, node_id: int, user_names: dict, now) -> bytes:
    """Return a ZIP with a consistent copy of the database and the names."""
    with tempfile.TemporaryDirectory() as temp:
        copy = Path(temp) / DATABASE
        with (
            closing(storage.connect_read_only()) as source,
            closing(sqlite3.connect(copy)) as db,
        ):
            source.backup(db)
        archive = Path(temp) / "backup.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as file:
            file.writestr(
                MANIFEST,
                json.dumps(
                    {
                        "format": BACKUP_FORMAT,
                        "created": now.isoformat(),
                        "node_id": node_id,
                        CONF_USER_NAMES: user_names,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
            )
            file.write(copy, DATABASE)
        return archive.read_bytes()


def restore_backup(
    archive: Path, folder: Path, name: str, node_id: int | None
) -> tuple[int, dict[str, str]]:
    """Unpack a backup as an unused database called name, ready to be adopted.

    Only known columns are copied into a database created here, so nothing else
    from the uploaded file is kept. Returns the station and the names.
    """
    target = folder / name
    try:
        with (
            zipfile.ZipFile(archive) as file,
            tempfile.TemporaryDirectory() as temp,
        ):
            prefix = _backup_prefix(file)
            if (
                file.getinfo(prefix + MANIFEST).file_size > MAX_MANIFEST_SIZE
                or file.getinfo(prefix + DATABASE).file_size > MAX_DATABASE_SIZE
            ):
                raise InvalidBackup
            manifest = json.loads(file.read(prefix + MANIFEST))
            if manifest["format"] != BACKUP_FORMAT:
                raise InvalidBackup
            station = manifest["node_id"]
            if type(station) is not int or not MIN_NODE_ID <= station <= MAX_NODE_ID:
                raise InvalidBackup
            if node_id not in (None, station):
                raise WrongStation(station)
            uploaded = Path(temp) / DATABASE
            with file.open(prefix + DATABASE) as packed, uploaded.open("wb") as copy:
                shutil.copyfileobj(packed, copy)
            staged = FifoStorage(Path(temp) / "staged.sqlite3")
            staged.initialize()
            with (
                closing(sqlite3.connect(staged.path)) as db,
                closing(_open_existing(uploaded)) as source,
            ):
                if source.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise InvalidBackup
                rows = source.execute(
                    f"SELECT id, {COLUMNS} FROM access_events ORDER BY id"
                )
                with db:
                    db.executemany(
                        f"""INSERT INTO access_events (id, {COLUMNS})
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        rows,
                    )
            folder.mkdir(parents=True, exist_ok=True)
            # Appears under its final name only once it is complete.
            partial = target.with_suffix(".tmp")
            try:
                shutil.copyfile(staged.path, partial)
                partial.rename(target)
            finally:
                partial.unlink(missing_ok=True)
            return station, _valid_names(manifest.get(CONF_USER_NAMES))
    except (KeyError, TypeError, zipfile.BadZipFile, sqlite3.DatabaseError) as err:
        raise InvalidBackup from err
    except json.JSONDecodeError as err:
        raise InvalidBackup from err
