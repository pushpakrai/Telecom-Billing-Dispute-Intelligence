from contextlib import contextmanager
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def connect(path):
    with sqlite3.connect(path, timeout=15) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
        finally:
            connection.close()


def initialize(connection):
    connection.executescript((ROOT / "sql/schema.sql").read_text())
