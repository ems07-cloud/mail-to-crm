"""Память обработанных писем (по Message-ID) в SQLite."""
import json
import sqlite3

FINAL = ("created", "noted", "skipped")


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS mails (
            message_id TEXT PRIMARY KEY, status TEXT, reason TEXT, lead_id INTEGER,
            subject TEXT, sender TEXT, received TEXT, kind TEXT,
            extracted TEXT, request TEXT, body TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP)""")
        self.db.commit()

    def get(self, mid: str):
        return self.db.execute("SELECT * FROM mails WHERE message_id=?", (mid,)).fetchone()

    def is_done(self, mid: str) -> bool:
        row = self.get(mid)
        return bool(row and row["status"] in FINAL)

    def save(self, p, status: str, reason: str = "", lead_id: int | None = None,
             request: list | None = None, extracted: dict | None = None, body: str = "") -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO mails (message_id,status,reason,lead_id,subject,sender,received,kind,"
            "extracted,request,body) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (p.message_id, status, reason, lead_id, p.subject, p.sender, p.received, p.kind,
             json.dumps(extracted, ensure_ascii=False) if extracted else None,
             json.dumps(request, ensure_ascii=False) if request else None, body))
        self.db.commit()

    def lead_for_thread(self, refs: list[str]):
        """Ищет сделку, созданную по одному из предыдущих писем цепочки. Возвращает (lead_id, ждём_ли_родителя)."""
        for ref in refs:
            row = self.get(ref)
            if row and row["lead_id"]:
                return row["lead_id"], False
            if row and row["status"] == "pending":
                return None, True
        return None, False

    def all(self):
        return self.db.execute("SELECT * FROM mails ORDER BY received, rowid").fetchall()
