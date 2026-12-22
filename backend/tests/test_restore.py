import sqlite3
from contextlib import closing

from check_restore import main
from storage import unit


def test_snapshot_validation(monkeypatch, tmp_path, capsys):
    reference = tmp_path / "reference.sqlite"
    candidate = tmp_path / "private-name.sqlite"
    monkeypatch.delenv("PIBZU_FIRESTORE", raising=False)
    monkeypatch.setenv("PIBZU_DB", str(reference))
    with unit() as db:
        db.put("parental_consents", {"accepted": False}, "guardian")
    args = [str(reference), str(candidate)]
    assert main(args) == 1
    assert not candidate.exists()
    assert main([str(reference)] * 2) == 1
    candidate.write_bytes(b"corrupt database")
    assert main(args) == 1
    candidate.write_bytes(reference.read_bytes())
    with closing(sqlite3.connect(candidate, isolation_level=None)) as db:
        db.execute("UPDATE docs SET body = json_set(body, '$.accepted', json('true'))")
        assert main(args) == 1
        db.execute("DELETE FROM docs")
        assert main(args) == 1
        assert main(args[::-1]) == 1
        reference.write_bytes(candidate.read_bytes())
        assert main(args) == 1
        db.execute("INSERT INTO docs VALUES ('users','guardian','{}')")
        reference.write_bytes(candidate.read_bytes())
        assert main(args) == 1
    assert "private-name" not in capsys.readouterr().out
