"""Snapshot a project's local records without buffering its history in the API."""

import json
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from .projects import Projects
from .storage import Storage


def export_workspace(path: Path, project_id: str) -> Path:
    with NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix="sitelab-export-",
        suffix=".json",
        delete=False,
    ) as output:
        destination = Path(output.name)
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN")
                project = Projects(db).get(project_id)
                if project is None:
                    raise LookupError(project_id)
                args = (project_id,)

                def write_records(name: str, entries: Iterable[dict]) -> None:
                    output.write(f',"{name}":[')
                    for index, entry in enumerate(entries):
                        if index:
                            output.write(",")
                        json.dump(
                            entry, output, ensure_ascii=False, separators=(",", ":")
                        )
                    output.write("]")

                output.write('{"schema_version":2,"project":')
                json.dump(project, output, ensure_ascii=False)
                audits = db.execute(
                    "SELECT * FROM audits WHERE project_id = ? ORDER BY created DESC, id DESC",
                    args,
                )
                write_records("audits", (Storage.decode(row) for row in audits))
                tasks = db.execute(
                    "SELECT id,data FROM tasks WHERE project_id = ? ORDER BY rowid DESC",
                    args,
                )
                write_records(
                    "tasks",
                    ({"id": row["id"], **json.loads(row["data"])} for row in tasks),
                )
                drafts = db.execute(
                    """
                    SELECT d.* FROM report_drafts d JOIN audits a ON a.id=d.audit_id
                    WHERE a.project_id = ? ORDER BY d.audit_id, d.mode
                    """,
                    args,
                )
                write_records(
                    "report_drafts",
                    (
                        {
                            "audit_id": row["audit_id"],
                            "mode": row["mode"],
                            "draft": json.loads(row["data"]),
                        }
                        for row in drafts
                    ),
                )
                versions = db.execute(
                    """
                    SELECT v.* FROM report_versions v JOIN audits a ON a.id=v.audit_id
                    WHERE a.project_id = ? ORDER BY v.created DESC, v.id DESC
                    """,
                    args,
                )
                write_records(
                    "report_versions",
                    (
                        {**dict(row), "content": row["content"].decode("utf-8")}
                        for row in versions
                    ),
                )
                output.write("}")
                output.flush()
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
        return destination
