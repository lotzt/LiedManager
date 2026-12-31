"""Fehlt in der Datenbank eine Medien-Spalte (z. B. umbenannt), dürfen die übrigen Medien weder verschwinden noch
per Abgleich bei anderen Geräten gelöscht werden."""
import json
import sqlite3

from database import DatabaseManager
from services import server_sync


def _make_db(path, with_audio1):
    con = sqlite3.connect(path)
    audio = "audio1 BLOB, " if with_audio1 else ""
    con.execute(f"CREATE TABLE Data (nummer TEXT, alias TEXT, titel TEXT, lyrics TEXT, {audio}"
                "audio2 BLOB, bild1 BLOB, bild2 BLOB, bild3 BLOB, bild4 BLOB)")
    con.execute(f"INSERT INTO Data (nummer, alias, titel, lyrics, {'audio1, ' if with_audio1 else ''}audio2, bild1) "
                f"VALUES ('p1', '', 'Eins', 'Text', {'?, ' if with_audio1 else ''}?, ?)",
                ((b"A1",) if with_audio1 else ()) + (b"A2", b"B1"))
    con.commit()
    con.close()


def test_media_readable_without_audio1(tmp_path):
    db_file = tmp_path / "songs.db"
    _make_db(db_file, with_audio1=False)
    db = DatabaseManager(str(db_file))
    row = db.get_song_full_data(1)
    assert row[5] is None                      # audio1 gibt es nicht
    assert row[6] == b"A2" and row[7] == b"B1"  # audio2 und bild1 sind da


def test_payload_omits_missing_columns(tmp_path):
    db_file = tmp_path / "songs.db"
    _make_db(db_file, with_audio1=False)
    conn = sqlite3.connect(db_file)
    columns = server_sync.ServerSync._local_columns(conn)
    payload = json.loads(server_sync.ServerSync._song_payload(conn, columns, 1))
    assert "audio1" not in payload["cols"] and "audio2" in payload["cols"]


def test_apply_keeps_unsent_columns(tmp_path):
    db_file = tmp_path / "songs.db"
    _make_db(db_file, with_audio1=True)
    sync = server_sync.ServerSync(str(db_file), "https://x.example/sync.php", "t" * 20, tmp_path / "state.db")
    state = sync._open_state()
    cols = {"titel": "Neu", "lyrics": "Text neu"}                       # Sender kennt keine Medien-Spalten
    sync._apply_one(state, "p1", "p1", cols, {"hash": "h", "deleted": 0}, (1, "dev"))
    row = sqlite3.connect(db_file).execute("SELECT titel, audio1, audio2, bild1 FROM Data").fetchone()
    assert row == ("Neu", b"A1", b"A2", b"B1")
