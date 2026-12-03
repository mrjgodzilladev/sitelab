"""Local SQLite history with a bounded volume and explicit schema version."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ACTIVE = ("Aguardando", "Validando destino", "Coletando dados", "Analisando")


class Storage:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.touch(mode=0o600, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in {0, 1}:
            self.db.close()
            raise RuntimeError("Versão do banco incompatível com o SiteLab.")
        if version == 0:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE audits (
                    id TEXT PRIMARY KEY, url TEXT NOT NULL, website TEXT NOT NULL,
                    created TEXT NOT NULL, status TEXT NOT NULL, demo INTEGER NOT NULL,
                    result TEXT, error TEXT
                );
                CREATE INDEX idx_audits_created ON audits(created);
                PRAGMA user_version = 1;
                COMMIT;
            """)
        with self.db:
            self.db.execute(
                "UPDATE audits SET status = ?, error = ? WHERE status IN (?, ?, ?, ?)",
                (
                    "Falhou",
                    "Auditoria interrompida pelo encerramento da aplicação.",
                    *ACTIVE,
                ),
            )

    @staticmethod
    def decode(row):
        if row is None:
            return None
        item = dict(row)
        item["demo"] = bool(item["demo"])
        if "result" in item:
            item["result"] = json.loads(item["result"]) if item["result"] else None
        return item

    def create(self, url, website, demo):
        audit_id = uuid4().hex
        with self.db:
            self.db.execute(
                "INSERT INTO audits VALUES (?, ?, ?, ?, ?, ?, NULL, NULL)",
                (
                    audit_id,
                    url,
                    website,
                    datetime.now(UTC).isoformat(),
                    ACTIVE[0],
                    demo,
                ),
            )
            self.db.execute(
                "DELETE FROM audits WHERE id IN (SELECT id FROM audits ORDER BY created DESC LIMIT -1 OFFSET 60)"
            )
        return self.get(audit_id)

    def get(self, audit_id):
        return self.decode(
            self.db.execute("SELECT * FROM audits WHERE id = ?", (audit_id,)).fetchone()
        )

    def list(self):
        return [
            self.decode(row)
            for row in self.db.execute(
                "SELECT id,url,website,created,status,demo,error FROM audits ORDER BY created DESC"
            )
        ]

    def update(self, audit_id, status, result=None, error=None):
        with self.db:
            self.db.execute(
                "UPDATE audits SET status = ?, result = ?, error = ? WHERE id = ?",
                (
                    status,
                    json.dumps(result, ensure_ascii=False) if result else None,
                    error,
                    audit_id,
                ),
            )

    def delete(self, audit_id):
        with self.db:
            self.db.execute("DELETE FROM audits WHERE id = ?", (audit_id,))

    def clear(self):
        with self.db:
            self.db.execute("DELETE FROM audits")
