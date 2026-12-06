"""Local SQLite history with a bounded volume and explicit schema version."""

from builtins import list as List
import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from .projects import Projects

ACTIVE = (
    "Aguardando",
    "Validando destino",
    "Coletando dados",
    "Analisando",
    "Finalizando",
)


class Storage:
    def __init__(self, path: Path):
        self.project_result_budget = int(
            os.environ.get("SITELAB_PROJECT_RESULT_BUDGET_BYTES", str(100 * 1024**2))
        )
        self.database_budget = int(
            os.environ.get("SITELAB_DATABASE_BUDGET_BYTES", str(256 * 1024**2))
        )
        if self.project_result_budget < 1:
            raise ValueError("O orçamento de resultados deve ser positivo.")
        if self.database_budget < 1024**2:
            raise ValueError("O orçamento do SQLite deve ser de pelo menos 1 MiB.")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.touch(mode=0o600, exist_ok=True)
        self.path = path.resolve()
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in {0, 1, 2, 3, 4, 5}:
            self.db.close()
            raise RuntimeError("Versão do banco incompatível com o SiteLab.")
        page_size = self.db.execute("PRAGMA page_size").fetchone()[0]
        self.db.execute(f"PRAGMA max_page_count = {max(1, self.database_budget // page_size)}")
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
        if version < 2:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE projects (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                ALTER TABLE audits ADD COLUMN project_id TEXT REFERENCES projects(id);
                ALTER TABLE audits ADD COLUMN scope TEXT;
                ALTER TABLE audits ADD COLUMN progress TEXT;
                CREATE INDEX idx_audits_project ON audits(project_id, created);
                CREATE TABLE tasks (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    data TEXT NOT NULL
                );
                CREATE INDEX idx_tasks_project ON tasks(project_id);
                PRAGMA user_version = 2;
                COMMIT;
            """)
        if version < 3:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE clients (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                ALTER TABLE projects ADD COLUMN client_id TEXT REFERENCES clients(id) ON DELETE SET NULL;
                CREATE INDEX idx_projects_client ON projects(client_id);
                PRAGMA user_version = 3;
                COMMIT;
            """)
        if version < 4:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE report_drafts (
                    audit_id TEXT NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
                    mode TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (audit_id, mode)
                );
                PRAGMA user_version = 4;
                COMMIT;
            """)
        if version < 5:
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE report_versions (
                    id TEXT PRIMARY KEY,
                    audit_id TEXT NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
                    mode TEXT NOT NULL, format TEXT NOT NULL, created TEXT NOT NULL,
                    identity TEXT NOT NULL, content BLOB NOT NULL
                );
                CREATE INDEX idx_report_versions_audit ON report_versions(audit_id, created);
                PRAGMA user_version = 5;
                COMMIT;
            """)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.projects = Projects(self.db)
        with self.db:
            self.db.execute(
                "UPDATE audits SET status = ?, error = ? WHERE status IN (?, ?, ?, ?, ?)",
                (
                    "Interrompido",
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
        for key in ("scope", "progress"):
            if item.get(key):
                item[key] = json.loads(item[key])
        return item

    def create(self, url, website, demo, project=None):
        audit_id = uuid4().hex
        with self.db:
            self.db.execute(
                """INSERT INTO audits (id, url, website, created, status, demo, project_id, scope)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    audit_id,
                    url,
                    website,
                    datetime.now(UTC).isoformat(),
                    ACTIVE[0],
                    demo,
                    project["id"] if project else None,
                    json.dumps(project, ensure_ascii=False) if project else None,
                ),
            )
            self.db.execute(
                "DELETE FROM audits WHERE id IN (SELECT id FROM audits WHERE project_id IS NULL ORDER BY created DESC LIMIT -1 OFFSET 60)"
            )
        return self.get(audit_id)

    def get(self, audit_id):
        return self.decode(
            self.db.execute("SELECT * FROM audits WHERE id = ?", (audit_id,)).fetchone()
        )

    def list(self, project_id=None, offset=0):
        query = "SELECT id,url,website,created,status,demo,error,project_id,progress FROM audits"
        if project_id is None:
            rows = self.db.execute(
                query + " ORDER BY created DESC, id DESC LIMIT 120 OFFSET ?", (offset,)
            )
        else:
            rows = self.db.execute(
                query
                + " WHERE project_id = ? ORDER BY created DESC, id DESC LIMIT 50 OFFSET ?",
                (project_id, offset),
            )
        return [self.decode(row) for row in rows]

    def progress(self, audit_id, **data):
        with self.db:
            self.db.execute(
                "UPDATE audits SET progress = ? WHERE id = ?",
                (json.dumps(data), audit_id),
            )

    def within_budget(self):
        # Bound persisted project sessions without silently deleting their history.
        count, size = self.db.execute(
            "SELECT count(*), coalesce(sum(length(CAST(result AS BLOB))), 0) FROM audits WHERE project_id IS NOT NULL"
        ).fetchone()
        return (
            count < 250
            and size < self.project_result_budget
            and self.database_footprint() <= self.database_budget
        )

    def database_footprint(self):
        size = 0
        for suffix in ("", "-wal", "-shm", "-journal"):
            try:
                size += self.path.with_name(self.path.name + suffix).stat().st_size
            except FileNotFoundError:
                pass
        return size

    def save_project_result(self, audit_id, status, result):
        serialized = json.dumps(result, ensure_ascii=False)
        remaining = self.project_result_budget - len(serialized.encode("utf-8"))
        with self.db:
            saved = self.db.execute(
                """
                UPDATE audits SET status = ?, result = ?, error = NULL WHERE id = ?
                AND project_id IS NOT NULL
                AND (SELECT coalesce(sum(length(CAST(result AS BLOB))), 0)
                     FROM audits WHERE project_id IS NOT NULL AND id <> ?) <= ?
                """,
                (status, serialized, audit_id, audit_id, remaining),
            )
            return saved.rowcount == 1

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

    def report_draft(self, audit_id: str, mode: str) -> dict | None:
        row = self.db.execute(
            "SELECT data FROM report_drafts WHERE audit_id = ? AND mode = ?",
            (audit_id, mode),
        ).fetchone()
        return json.loads(row["data"]) if row else None

    def save_report_draft(self, audit_id: str, mode: str, data: str) -> None:
        with self.db:
            self.db.execute(
                """INSERT INTO report_drafts (audit_id, mode, data) VALUES (?, ?, ?)
                   ON CONFLICT(audit_id, mode) DO UPDATE SET data = excluded.data""",
                (audit_id, mode, data),
            )

    def list_report_versions(self, audit_id: str, offset: int) -> List[dict]:
        return [
            dict(row)
            for row in self.db.execute(
                """SELECT id, mode, format, created, identity FROM report_versions
                   WHERE audit_id = ? ORDER BY created DESC, id DESC LIMIT 25 OFFSET ?""",
                (audit_id, offset),
            )
        ]

    def archive_report(
        self, audit_id: str, mode: str, format_: str, identity: str, content: bytes
    ) -> str:
        count, used = self.db.execute(
            "SELECT count(*), coalesce(sum(length(content)), 0) FROM report_versions"
        ).fetchone()
        if (
            count >= 100
            or len(content) > 4 * 1024**2
            or used + len(content) > 24 * 1024**2
        ):
            raise ValueError(
                "Limite de versões locais atingido. Baixe o relatório ou exclua uma versão antiga."
            )
        version_id = uuid4().hex
        with self.db:
            self.db.execute(
                "INSERT INTO report_versions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    version_id,
                    audit_id,
                    mode,
                    format_,
                    datetime.now(UTC).isoformat(),
                    identity,
                    content,
                ),
            )
        return version_id

    def report_version(self, audit_id: str, version_id: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM report_versions WHERE audit_id = ? AND id = ?",
            (audit_id, version_id),
        ).fetchone()

    def delete_report_version(self, audit_id: str, version_id: str) -> bool:
        with self.db:
            return (
                self.db.execute(
                    "DELETE FROM report_versions WHERE audit_id = ? AND id = ?",
                    (audit_id, version_id),
                ).rowcount
                == 1
            )
