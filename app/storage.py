"""Thin wrapper around keboola-query-service Client.

Reads the four platform-provided env vars at import time and exposes
`select` and `execute` helpers. Loads `.env` via python-dotenv when
available (dev only).
"""
import json
import os
from typing import Any

try:  # dev-only — silently ignored in container
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except ImportError:
    pass

from keboola_query_service import Client


class Storage:
    def __init__(self) -> None:
        self.branch_id = os.environ["BRANCH_ID"]
        manifest_path = os.environ["KBC_WORKSPACE_MANIFEST_PATH"]
        with open(manifest_path) as f:
            self.workspace_id = json.load(f)["workspaceId"]
        self.client = Client(
            base_url=os.environ["QUERY_SERVICE_URL"],
            token=os.environ["KBC_TOKEN"],
        )

    def select(self, sql: str) -> list[dict[str, Any]]:
        result = self.client.execute_query(
            branch_id=self.branch_id,
            workspace_id=self.workspace_id,
            statements=[sql],
        )[0]
        cols = [c.name for c in result.columns]
        return [dict(zip(cols, row)) for row in result.data]

    def execute(self, sql: str) -> None:
        self.client.execute_query(
            branch_id=self.branch_id,
            workspace_id=self.workspace_id,
            statements=[sql],
        )


storage = Storage()
