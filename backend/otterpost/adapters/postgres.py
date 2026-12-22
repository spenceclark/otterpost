"""Only the Otto schema and private checkpointer are available to this runtime."""

from typing import Any

from psycopg import AsyncConnection

type Connection = AsyncConnection[dict[str, Any]]
