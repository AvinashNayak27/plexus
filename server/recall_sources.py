"""Enrich recall results with dataset source metadata."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from config import Settings
from provisioning import CogneeDatasetProvisioner


def extract_data_id(result: dict[str, Any]) -> str | None:
    metadata = result.get("metadata")
    if isinstance(metadata, dict):
        for key in ("data_id", "dataId"):
            if value := metadata.get(key):
                return str(value)

    raw = result.get("raw")
    if isinstance(raw, dict):
        for key in ("data_id", "dataId", "document_id"):
            if value := raw.get(key):
                return str(value)
        nested = raw.get("metadata")
        if isinstance(nested, dict):
            for key in ("data_id", "dataId"):
                if value := nested.get(key):
                    return str(value)

    for key in ("data_id", "dataId", "document_id"):
        if value := result.get(key):
            return str(value)
    return None


def extract_document_name(result: dict[str, Any]) -> str | None:
    metadata = result.get("metadata")
    if isinstance(metadata, dict):
        if value := metadata.get("document_name"):
            return str(value)

    raw = result.get("raw")
    if isinstance(raw, dict):
        if value := raw.get("document_name"):
            return str(value)
        nested = raw.get("metadata")
        if isinstance(nested, dict) and (value := nested.get("document_name")):
            return str(value)

    if value := result.get("document_name"):
        return str(value)
    return None


def resolve_source_data(
    result: dict[str, Any],
    *,
    by_id: dict[str, dict[str, Any]],
    by_name: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    data_id = extract_data_id(result)
    if data_id and data_id in by_id:
        return by_id[data_id]

    document_name = extract_document_name(result)
    if document_name and document_name in by_name:
        return by_name[document_name]

    if data_id:
        return {
            "id": data_id,
            "name": document_name,
            "created_at": None,
            "updated_at": None,
            "extension": None,
            "mime_type": None,
            "raw_data_location": None,
            "dataset_id": None,
        }
    return None


async def enrich_recall_results_with_sources(
    results: list[Any],
    *,
    dataset_id: UUID,
    settings: Settings,
) -> list[Any]:
    if not results:
        return results

    data_items = await CogneeDatasetProvisioner(settings).list_data(dataset_id)
    by_id = {str(item["id"]): item for item in data_items if item.get("id")}
    by_name = {str(item["name"]): item for item in data_items if item.get("name")}

    enriched: list[Any] = []
    for result in results:
        if not isinstance(result, dict):
            enriched.append(result)
            continue

        item = dict(result)
        origin = item.get("source")
        if isinstance(origin, str) and origin in {"graph", "session", "trace", "graph_context"}:
            item["source_type"] = item.pop("source")

        source_data = resolve_source_data(item, by_id=by_id, by_name=by_name)
        if source_data is not None:
            item["source"] = source_data
        enriched.append(item)
    return enriched
