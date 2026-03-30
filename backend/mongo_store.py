import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from bson.binary import Binary
from pymongo import MongoClient
from pymongo.collection import Collection


_CLIENT: MongoClient | None = None
_INDEX_READY = False


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def mongo_enabled() -> bool:
    return bool(os.getenv("MONGODB_URI"))


def _db():
    global _CLIENT
    uri = os.getenv("MONGODB_URI")
    if not uri:
        return None
    if _CLIENT is None:
        _CLIENT = MongoClient(uri, appname="ecommerce-agentic-analytics")
    db_name = os.getenv("MONGODB_DB", "ecommerce_agentic_analytics")
    return _CLIENT[db_name]


def _ensure_indexes() -> None:
    global _INDEX_READY
    if _INDEX_READY:
        return
    db = _db()
    if db is None:
        return
    db["files"].create_index("file_key", unique=True)
    db["datasets"].create_index("source", unique=True)
    db["query_logs"].create_index("created_at")
    db["email_jobs"].create_index("job_id", unique=True)
    _INDEX_READY = True


def _files() -> Collection | None:
    db = _db()
    if db is None:
        return None
    _ensure_indexes()
    return db["files"]


def _datasets() -> Collection | None:
    db = _db()
    if db is None:
        return None
    _ensure_indexes()
    return db["datasets"]


def store_file_bytes(
    file_key: str,
    file_name: str,
    source: str,
    content: bytes,
    metadata: dict[str, Any] | None = None,
) -> bool:
    col = _files()
    if col is None:
        return False
    digest = hashlib.sha256(content).hexdigest()
    now = _utc_now()
    col.update_one(
        {"file_key": file_key},
        {
            "$set": {
                "file_key": file_key,
                "file_name": file_name,
                "source": source,
                "size_bytes": len(content),
                "sha256": digest,
                "content": Binary(content),
                "metadata": metadata or {},
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    return True


def store_json_snapshot(file_key: str, file_name: str, source: str, payload: Any) -> bool:
    encoded = json.dumps(payload, default=str).encode("utf-8")
    return store_file_bytes(
        file_key=file_key,
        file_name=file_name,
        source=source,
        content=encoded,
        metadata={"content_type": "application/json"},
    )


def store_dataframe(source: str, df: pd.DataFrame, origin: str, file_name: str | None = None) -> bool:
    col = _datasets()
    if col is None:
        return False
    now = _utc_now()
    rows, cols = df.shape
    preview = df.head(20).to_dict("records")
    col.update_one(
        {"source": source},
        {
            "$set": {
                "source": source,
                "origin": origin,
                "file_name": file_name,
                "row_count": int(rows),
                "column_count": int(cols),
                "columns": df.columns.tolist(),
                "preview_rows": preview,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    return True


def log_query(question: str, period: str | None, source: str | None, result: dict[str, Any]) -> None:
    db = _db()
    if db is None:
        return
    _ensure_indexes()
    db["query_logs"].insert_one(
        {
            "question": question,
            "period": period,
            "source": source,
            "result": result,
            "created_at": _utc_now(),
        }
    )


def upsert_email_job(job: dict[str, Any]) -> None:
    db = _db()
    if db is None:
        return
    _ensure_indexes()
    db["email_jobs"].update_one({"job_id": job["job_id"]}, {"$set": job}, upsert=True)


def storage_status() -> dict[str, Any]:
    db = _db()
    if db is None:
        return {"enabled": False, "database": None, "files": 0, "datasets": 0}
    _ensure_indexes()
    return {
        "enabled": True,
        "database": db.name,
        "files": db["files"].count_documents({}),
        "datasets": db["datasets"].count_documents({}),
        "query_logs": db["query_logs"].count_documents({}),
        "email_jobs": db["email_jobs"].count_documents({}),
    }


def sync_local_csv_files(data_root: Path) -> dict[str, Any]:
    if not mongo_enabled():
        return {"enabled": False, "processed": 0}

    processed = 0
    stored = 0
    skipped = 0
    for file_path in data_root.rglob("*"):
        if not file_path.is_file():
            continue
        processed += 1
        try:
            content = file_path.read_bytes()
            rel = str(file_path.relative_to(data_root.parent))
            ok = store_file_bytes(
                file_key=f"local::{rel}",
                file_name=file_path.name,
                source="local_seed",
                content=content,
                metadata={"relative_path": rel},
            )
            if ok:
                stored += 1
        except Exception:
            skipped += 1

    return {"enabled": True, "processed": processed, "stored": stored, "skipped": skipped}
