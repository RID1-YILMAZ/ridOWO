import sqlite3

from utils.constants import database_version
from utils.database import create_database


def test_database_create_and_non_destructive_migration(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "utils" / "data").mkdir(parents=True)
    db_path = tmp_path / "utils" / "data" / "db.sqlite"

    create_database(str(db_path))
    assert db_path.exists()

    # Insert sample user row and set an older version to trigger migration
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT OR REPLACE INTO user_stats (user_id, cowoncy) VALUES (?, ?)",
        ("123456", 9999),
    )
    conn.execute(
        "INSERT OR REPLACE INTO meta_data (key, value) VALUES (?, ?)",
        ("version", "0.0.1"),
    )
    conn.commit()
    conn.close()

    create_database(str(db_path))

    conn = sqlite3.connect(str(db_path))
    row = conn.execute("SELECT cowoncy FROM user_stats WHERE user_id = '123456'").fetchone()
    ver = conn.execute("SELECT value FROM meta_data WHERE key = 'version'").fetchone()
    conn.close()

    assert row is not None and row[0] == 9999
    assert ver is not None and str(ver[0]) == database_version
    backups = list((tmp_path / "backup").glob("db.sqlite.pre_*.bak"))
    assert len(backups) == 1
