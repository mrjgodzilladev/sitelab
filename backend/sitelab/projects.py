"""Project contracts and local workspace persistence."""

import json
import re
from urllib.parse import urlsplit
from uuid import uuid4
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .security import normalize


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    url: str = Field(max_length=2048)
    objectives: str = Field(default="", max_length=2000)
    notes: str = Field(default="", max_length=4000)
    archived: bool = False
    client_id: str | None = Field(default=None, max_length=32)
    max_pages: int = Field(default=100, ge=1, le=100)
    max_depth: int = Field(default=3, ge=0, le=5)

    @field_validator("url")
    @classmethod
    def valid_scope(cls, value):
        url = normalize(value)
        if "?" in value or "#" in value or not safe_path(urlsplit(url).path):
            raise ValueError(
                "Informe um endereço de escopo sem parâmetros ou segmentos ambíguos."
            )
        return url


def safe_path(path):
    return (
        bool(re.fullmatch(r"/[a-zA-Z0-9._~/-]*", path))
        and all(segment not in {".", ".."} for segment in path.split("/"))
        and "//" not in path
    )


def in_scope(candidate, scope):
    target, root = urlsplit(candidate), urlsplit(scope)
    prefix = root.path.rstrip("/")
    return (
        target[:2] == root[:2]
        and not target.query
        and safe_path(target.path)
        and (target.path == prefix or target.path.startswith(prefix + "/"))
    )


class Projects:
    def __init__(self, db):
        self.db = db

    def get(self, project_id):
        row = self.db.execute(
            "SELECT data, client_id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        return (
            {"id": project_id, **json.loads(row["data"]), "client_id": row["client_id"]}
            if row
            else None
        )

    def list(self, offset, client_id=None):
        where, params = (
            (" WHERE client_id = ?", (client_id,))
            if client_id is not None
            else ("", ())
        )
        rows = self.db.execute(
            "SELECT id, data, client_id FROM projects"
            + where
            + " ORDER BY rowid DESC LIMIT 50 OFFSET ?",
            (*params, offset),
        )
        return [
            {"id": row["id"], **json.loads(row["data"]), "client_id": row["client_id"]}
            for row in rows
        ]

    def save(self, data, project_id=None):
        payload = data.model_dump_json(exclude={"client_id"})
        with self.db:
            if project_id:
                self.db.execute(
                    "UPDATE projects SET data = ?, client_id = ? WHERE id = ?",
                    (payload, data.client_id, project_id),
                )
            else:
                project_id = uuid4().hex
                self.db.execute(
                    "INSERT INTO projects (id, data, client_id) VALUES (?, ?, ?)",
                    (project_id, payload, data.client_id),
                )
        return self.get(project_id)


class ClientInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    website: str = Field(default="", max_length=2048)
    notes: str = Field(default="", max_length=4000)
    archived: bool = False
    next_action: str = Field(default="", max_length=1000)
    status: Literal["Prospecto", "Ativo", "Encerrado"] = "Prospecto"

    @field_validator("website")
    @classmethod
    def valid_website(cls, value):
        return ProjectInput.valid_scope(value) if value else ""


class Clients:
    def __init__(self, db):
        self.db = db

    def list(self, offset):
        return [
            {"id": row["id"], **json.loads(row["data"])}
            for row in self.db.execute(
                "SELECT id, data FROM clients ORDER BY rowid DESC LIMIT 50 OFFSET ?",
                (offset,),
            )
        ]

    def get(self, client_id):
        row = self.db.execute(
            "SELECT data FROM clients WHERE id = ?", (client_id,)
        ).fetchone()
        return {"id": client_id, **json.loads(row["data"])} if row else None

    def save(self, data, client_id=None):
        payload = data.model_dump_json()
        with self.db:
            if client_id:
                self.db.execute(
                    "UPDATE clients SET data = ? WHERE id = ?", (payload, client_id)
                )
            else:
                client_id = uuid4().hex
                self.db.execute(
                    "INSERT INTO clients VALUES (?, ?)", (client_id, payload)
                )
        return self.get(client_id)

    def delete(self, client_id):
        with self.db:
            self.db.execute("DELETE FROM clients WHERE id = ?", (client_id,))
