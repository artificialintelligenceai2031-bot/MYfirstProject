"""Compare two offline PIBZU SQLite snapshots without printing record contents."""
import argparse
import json
import sqlite3
from contextlib import closing
from itertools import zip_longest
from pathlib import Path


def records(db):
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("BEGIN")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError
    schema = db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    if schema != [("table", "docs")]:
        raise ValueError
    columns = [(r[1], r[2], r[3], r[5]) for r in db.execute("PRAGMA table_info(docs)")]
    if columns != [("t", "TEXT", 0, 1), ("id", "TEXT", 0, 2), ("body", "TEXT", 1, 0)]:
        raise ValueError
    for table, uid, body in db.execute("SELECT t,id,body FROM docs ORDER BY t COLLATE BINARY,id COLLATE BINARY"):
        if not all(isinstance(v, str) and v for v in (table, uid, body)):
            raise ValueError
        data = json.loads(body)
        if not isinstance(data, dict) or data.get("id") != uid:
            raise ValueError
        yield table, uid, body


def verify(reference, candidate):
    if reference.samefile(candidate):
        raise ValueError
    with closing(sqlite3.connect(reference.resolve().as_uri() + "?mode=ro", uri=True)) as source, \
            closing(sqlite3.connect(candidate.resolve().as_uri() + "?mode=ro", uri=True)) as restored:
        count = 0
        for expected, actual in zip_longest(records(source), records(restored)):
            if expected != actual:
                raise ValueError
            count += 1
        if not count:
            raise ValueError
        return count


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args(argv)
    try:
        count = verify(args.reference, args.candidate)
    except (OSError, sqlite3.Error, ValueError, RuntimeError):
        print("Restore blocked. Check snapshot validity, paths and changes since backup.")
        return 1
    print(f"Matched {count} records. Verify reference freshness and external systems separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
