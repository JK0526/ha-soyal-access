"""Records survive a removed integration and a move to another host."""

import io
import json
import shutil
import sqlite3
import zipfile
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from custom_components.soyal_access import history_files
from custom_components.soyal_access.const import DOMAIN
from custom_components.soyal_access.fifo_storage import FifoStorage
from custom_components.soyal_access.history_files import (
    InvalidBackup,
    WrongStation,
    create_backup,
    restore_backup,
)
from tests.test_ha import gateway
from tests.test_history_query import save

UPLOAD = "0123456789abcdef0123456789abcdef"
pytestmark = pytest.mark.usefixtures("enable_custom_integrations", "socket_enabled")


@pytest.fixture(autouse=True)
def skip_network_polling(monkeypatch):
    monkeypatch.setattr(
        "custom_components.soyal_access.hub.Hub.start_polling", lambda self: None
    )


def rows(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT * FROM access_events ORDER BY id").fetchall()


def folder(hass):
    return Path(hass.config.path("soyal_access_fifo"))


async def add(hass, port, **data):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"host": "127.0.0.1", "port": port, "node_id": 2, **data}
    )


async def choose(hass, flow, history):
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"history": history}
    )
    await hass.async_block_till_done()
    return flow


async def removed_entry(hass, port, names=None):
    """Add a Gateway, record two events and remove the integration again."""
    entry = (await add(hass, port))["result"]
    await hass.async_block_till_done()
    storage = entry.runtime_data.fifo_storage
    save(storage, "2026-12-21T08:00:00", 10)
    save(storage, "2026-12-22T08:30:00", 2)
    if names:
        hass.config_entries.async_update_entry(entry, options={"user_names": names})
    before = rows(storage.path)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert rows(storage.path) == before
    return storage.path, before


async def test_removed_records_and_names_can_be_kept(hass):
    async with gateway() as (port, _, _):
        old, before = await removed_entry(hass, port, {"2": "小明"})
        flow = await add(hass, port)
        assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "history")
        (selector,) = flow["data_schema"].schema.values()
        first, last = selector.config["options"]
        assert first["value"] == old.name
        assert "2" in first["label"] and "2026-12-22 08:30" in first["label"]
        assert last["value"] == "new"

        entry = (await choose(hass, flow, old.name))["result"]
        path = entry.runtime_data.fifo_storage.path
        assert path.stem == entry.entry_id and rows(path) == before
        assert entry.options == {"user_names": {"2": "小明"}}
        assert "history_file" not in entry.data
        assert not old.exists() and not old.with_suffix(".json").exists()

        # New events continue in the same database, also after a reload.
        save(entry.runtime_data.fifo_storage, "2026-12-22T09:00:00", 2)
        assert await hass.config_entries.async_reload(entry.entry_id)
        assert len(rows(path)) == 3
        await hass.config_entries.async_unload(entry.entry_id)


async def test_starting_empty_leaves_old_records_untouched(hass):
    async with gateway() as (port, _, _):
        old, before = await removed_entry(hass, port)
        entry = (await choose(hass, await add(hass, port), "new"))["result"]
        assert rows(entry.runtime_data.fifo_storage.path) == []
        assert rows(old) == before
        await hass.config_entries.async_unload(entry.entry_id)


async def test_only_unused_records_of_the_station_are_offered(hass):
    async with gateway() as (port, _, _), gateway() as (other, _, _):
        await removed_entry(hass, port)
        (folder(hass) / "broken.sqlite3").write_bytes(b"not a database" * 100)
        flow = await add(hass, other, node_id=3)
        assert flow["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = flow["result"]
        save(entry.runtime_data.fifo_storage, "2026-12-22T08:00:00", node=2)
        # The database of an existing entry is never offered.
        flow = await add(hass, port)
        (selector,) = flow["data_schema"].schema.values()
        assert len(selector.config["options"]) == 2
        await hass.config_entries.async_unload(entry.entry_id)


async def test_failed_adoption_keeps_the_file_and_the_door(hass, caplog):
    async with gateway() as (port, _, _):
        old, before = await removed_entry(hass, port)
        flow = await add(hass, port)
        with patch.object(Path, "rename", side_effect=OSError):
            entry = (await choose(hass, flow, old.name))["result"]
        assert entry.state is ConfigEntryState.LOADED
        assert rows(old) == before
        assert "could not be taken over" in caplog.text
        await hass.config_entries.async_unload(entry.entry_id)


def test_adopt_never_replaces_a_database(tmp_path):
    for name in ("old", "new"):
        FifoStorage(tmp_path / f"{name}.sqlite3").initialize()
    with pytest.raises(FileExistsError):
        history_files.adopt(tmp_path, "old.sqlite3", tmp_path / "new.sqlite3")
    assert (tmp_path / "old.sqlite3").exists()


@pytest.fixture
def backup(tmp_path):
    storage = FifoStorage(tmp_path / "source.sqlite3")
    storage.initialize()
    save(storage, "2026-12-21T08:00:00", 10)
    save(storage, None, 2)
    storage.save_ha_event(2, "ha_pulse_open", "r", "2026-12-22T09:00:00", "id", "A")
    content = create_backup(storage, 2, {"10": "志豪"}, dt_util.now())
    archive = tmp_path / "backup.zip"
    archive.write_bytes(content)
    return archive, rows(storage.path)


def rewrite(archive, manifest=None, database=None):
    with zipfile.ZipFile(archive) as file:
        parts = {name: file.read(name) for name in file.namelist()}
    details = json.loads(parts["backup.json"]) | (manifest or {})
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("backup.json", json.dumps(details))
        file.writestr(
            "history.sqlite3", database if database else parts["history.sqlite3"]
        )


def test_backup_round_trip(tmp_path, backup):
    archive, before = backup
    target = tmp_path / "config"
    assert restore_backup(archive, target, "r.sqlite3", None) == (2, {"10": "志豪"})
    assert rows(target / "r.sqlite3") == before
    assert [path.name for path in target.iterdir()] == ["r.sqlite3"]


@pytest.mark.parametrize(
    "change",
    [
        {"manifest": {"format": 2}},
        {"manifest": {"node_id": "2"}},
        {"manifest": {"node_id": 300}},
        {"database": b"garbage" * 1000},
    ],
)
def test_invalid_backups_leave_nothing(tmp_path, backup, change):
    rewrite(backup[0], **change)
    target = tmp_path / "config"
    with pytest.raises(InvalidBackup):
        restore_backup(backup[0], target, "r.sqlite3", None)
    assert not target.exists()


def test_backup_of_another_station_or_file_type_is_rejected(tmp_path, backup):
    with pytest.raises(WrongStation) as err:
        restore_backup(backup[0], tmp_path / "config", "r.sqlite3", 3)
    assert err.value.station == 2
    other = tmp_path / "other.zip"
    other.write_bytes(b"text")
    with pytest.raises(InvalidBackup):
        restore_backup(other, tmp_path / "config", "r.sqlite3", None)


@pytest.mark.parametrize("folder_name", ["", "soyal-access-node02-20261222/"])
def test_backup_zipped_again_on_a_mac(tmp_path, backup, folder_name):
    archive, before = backup
    again = tmp_path / "again.zip"
    with zipfile.ZipFile(archive) as file, zipfile.ZipFile(again, "w") as copy:
        for name in file.namelist():
            copy.writestr(folder_name + name, file.read(name))
            copy.writestr(f"__MACOSX/{folder_name}._{name}", b"metadata")
        copy.writestr(f"{folder_name}.DS_Store", b"metadata")
    target = tmp_path / "config"
    assert restore_backup(again, target, "r.sqlite3", 2)[0] == 2
    assert rows(target / "r.sqlite3") == before


def test_only_known_columns_are_taken_from_a_backup(tmp_path, backup):
    database = tmp_path / "source.sqlite3"
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("CREATE TABLE extra (x)")
        db.execute(
            "CREATE TRIGGER t AFTER INSERT ON access_events BEGIN DELETE FROM access_events; END"
        )
    rewrite(backup[0], database=database.read_bytes())
    restore_backup(backup[0], tmp_path / "config", "r.sqlite3", None)
    with closing(sqlite3.connect(tmp_path / "config" / "r.sqlite3")) as db:
        names = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    assert names == {"access_events", "sqlite_sequence"}


def uploaded(source, temp):
    """Stand in for HA's upload helper, which hands out a temporary copy."""

    @contextmanager
    def process(_hass, file_id):
        assert file_id == UPLOAD
        yield Path(shutil.copy(source, temp))

    return patch(
        "custom_components.soyal_access.config_flow.process_uploaded_file", process
    )


async def test_add_from_backup_without_a_station(hass, tmp_path, backup):
    archive, before = backup
    async with gateway() as (port, _, received):
        with uploaded(archive, tmp_path / "upload"):
            flow = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": SOURCE_USER}
            )
            flow = await hass.config_entries.flow.async_configure(
                flow["flow_id"],
                {
                    "host": "127.0.0.1",
                    "port": port,
                    "restore": {"backup": UPLOAD},
                },
            )
        assert flow["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        entry = flow["result"]
        assert entry.data == {"host": "127.0.0.1", "port": port, "node_id": 2}
        assert entry.options == {"user_names": {"10": "志豪"}}
        assert rows(entry.runtime_data.fifo_storage.path) == before
        assert received.empty()  # the station was not searched
        await hass.config_entries.async_unload(entry.entry_id)


async def test_add_from_a_wrong_backup_shows_an_error(hass, tmp_path, backup):
    with uploaded(backup[0], tmp_path / "upload"):
        flow = await add(hass, 502, node_id=5, restore={"backup": UPLOAD})
    assert flow["type"] is FlowResultType.FORM
    assert flow["errors"] == {"node_id": "backup_station"}
    assert flow["description_placeholders"] == {"station": "2"}


async def test_an_expired_upload_asks_for_the_file_again(hass):
    flow = await add(hass, 502, restore={"backup": UPLOAD})
    assert flow["errors"] == {"base": "backup_missing"}


async def test_download_is_for_administrators_only(
    hass, hass_client, hass_client_no_auth, hass_read_only_access_token
):
    assert await async_setup_component(hass, "http", {})
    async with gateway() as (port, _, _):
        entry = (await add(hass, port))["result"]
        await hass.async_block_till_done()
        save(entry.runtime_data.fifo_storage, "2026-12-22T08:00:00")
        url = f"/api/{DOMAIN}/backup/{entry.entry_id}"

        client = await hass_client()
        response = await client.get(url)
        assert response.status == 200
        assert "soyal-access-node02-" in response.headers["Content-Disposition"]
        with zipfile.ZipFile(io.BytesIO(await response.read())) as file:
            assert json.loads(file.read("backup.json"))["node_id"] == 2
        assert (await client.get(f"/api/{DOMAIN}/backup/missing")).status == 404

        flow = await hass.config_entries.options.async_init(entry.entry_id)
        assert flow["menu_options"] == ["names", "backup"]
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "backup"}
        )
        assert flow["reason"] == "backup_ready"
        assert f'href="{url}?authSig=' in flow["description_placeholders"]["link"]

        anonymous = await hass_client_no_auth()
        assert (await anonymous.get(url)).status == 401
        denied = await anonymous.get(
            url, headers={"Authorization": f"Bearer {hass_read_only_access_token}"}
        )
        assert denied.status == 401
        await hass.config_entries.async_unload(entry.entry_id)
