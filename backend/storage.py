"""A request-scoped unit of work with the same record representation locally and in Firestore."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import cache
from pathlib import Path

from fastapi import HTTPException


def now():
    return datetime.now(timezone.utc).isoformat()


def key():
    return uuid.uuid4().hex


def check(condition, message="Access denied", code=403):
    if not condition:
        raise HTTPException(code, message)


def valid_id(value):
    return isinstance(value, str) and 0 < len(value) <= 160 and "/" not in value and value not in (".", "..")


def document_id(value):
    check(valid_id(value), "Invalid document id", 422)
    return value


@cache
def firestore():
    from google.cloud.firestore import Client
    return Client()


class Unit:
    def __init__(self, conn=None):
        self.conn = conn
        self.changes = {}
        self.tx = None

    def get(self, table, uid, required=False):
        document_id(uid)
        if (table, uid) in self.changes:
            value = self.changes[table, uid]
        elif self.tx is not None:
            value = firestore().collection(table).document(uid).get(transaction=self.tx).to_dict()
        else:
            row = self.conn.execute("SELECT body FROM docs WHERE t=? AND id=?", (table, uid)).fetchone()
            value = json.loads(row[0]) if row else None
        if required:
            check(value is not None, "Not found", 404)
        return value

    def rows(self, table, **filters):
        if self.tx is not None:
            from google.cloud.firestore_v1.base_query import FieldFilter
            query = firestore().collection(table)
            for field, value in filters.items():
                query = query.where(filter=FieldFilter(field, "==", value))
            rows = {s.id: s.to_dict() for s in query.stream(transaction=self.tx)}
        else:
            clauses = ["t=?"] + [f"json_extract(body,'$.{field}')=?" for field in filters]
            rows = {i: json.loads(v) for i, v in self.conn.execute(
                "SELECT id,body FROM docs WHERE " + " AND ".join(clauses), [table, *filters.values()])}
        for (name, i), value in self.changes.items():
            if name == table:
                if value and all(value.get(f) == v for f, v in filters.items()):
                    rows[i] = value
                else:
                    rows.pop(i, None)
        return sorted(rows.values(), key=lambda row: row.get("created_at", ""), reverse=True)

    def put(self, table, data, uid=None):
        uid = document_id(uid or data.get("id") or key())
        row = {**data, "id": uid}
        self.changes[table, uid] = row
        return row

    def delete(self, table, uid):
        self.changes[table, document_id(uid)] = None

    def audit(self, actor, action, target):
        self.put("audit_logs", {"actor": actor, "action": action, "target": target, "created_at": now()})

    def flush(self):
        for (table, uid), row in self.changes.items():
            if self.tx is not None:
                ref = firestore().collection(table).document(uid)
                if row is None:
                    self.tx.delete(ref)
                else:
                    self.tx.set(ref, row)
            elif row is None:
                self.conn.execute("DELETE FROM docs WHERE t=? AND id=?", (table, uid))
            else:
                self.conn.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?)", (table, uid, json.dumps(row)))


@contextmanager
def unit():
    if os.getenv("PIBZU_FIRESTORE") == "1":
        # Use the SDK's transaction generator so reads and deferred writes share one snapshot.
        from google.api_core.exceptions import Aborted, Conflict
        db = Unit()
        tx = firestore().transaction()
        tx._begin()
        db.tx = tx
        try:
            yield db
            db.flush()
        except BaseException:
            tx._rollback()
            raise
        try:
            tx._commit()
        except (Aborted, Conflict):
            raise HTTPException(409, "Concurrent update, please retry")
    else:
        path = Path(os.getenv("PIBZU_DB", "data/pibzu.sqlite"))
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
        try:
            conn.execute("CREATE TABLE IF NOT EXISTS docs(t TEXT,id TEXT,body TEXT NOT NULL,PRIMARY KEY(t,id))")
            conn.execute("BEGIN IMMEDIATE")
            db = Unit(conn)
            yield db
            db.flush()
            conn.commit()
        finally:
            conn.close()
