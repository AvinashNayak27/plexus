import asyncio
import json
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from config import Settings
from recall_sources import enrich_recall_results_with_sources, extract_data_id, resolve_source_data


def test_extract_data_id_from_metadata():
    result = {"metadata": {"data_id": "abc-123", "document_name": "notes.txt"}}
    assert extract_data_id(result) == "abc-123"


def test_resolve_source_data_by_id():
    source = {
        "id": "abc-123",
        "name": "notes.txt",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": None,
        "extension": "txt",
        "mime_type": "text/plain",
        "raw_data_location": "s3://bucket/notes.txt",
        "dataset_id": "dataset-1",
    }
    by_id = {"abc-123": source}
    resolved = resolve_source_data(
        {"metadata": {"data_id": "abc-123"}},
        by_id=by_id,
        by_name={},
    )
    assert resolved == source


def test_resolve_source_data_by_document_name():
    source = {
        "id": "abc-123",
        "name": "notes.txt",
        "created_at": None,
        "updated_at": None,
        "extension": "txt",
        "mime_type": "text/plain",
        "raw_data_location": None,
        "dataset_id": "dataset-1",
    }
    resolved = resolve_source_data(
        {"metadata": {"document_name": "notes.txt"}},
        by_id={},
        by_name={"notes.txt": source},
    )
    assert resolved == source


def test_enrich_recall_results_with_sources():
    dataset_id = uuid4()
    data_id = str(uuid4())
    settings = Settings(
        COGNEE_API_KEY="test",
        COGNEE_SERVICE_URL="https://cognee.example",
    )
    dataset_item = {
        "id": data_id,
        "name": "webhook.json",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": None,
        "extension": "json",
        "mime_type": "application/json",
        "raw_data_location": "s3://bucket/webhook.json",
        "dataset_id": str(dataset_id),
    }
    recall_results = [
        {
            "source": "graph",
            "text": "remembered fact",
            "metadata": {"data_id": data_id, "document_name": "webhook.json"},
        }
    ]

    with patch(
        "recall_sources.CogneeDatasetProvisioner.list_data",
        new=AsyncMock(return_value=[dataset_item]),
    ):
        enriched = asyncio.run(
            enrich_recall_results_with_sources(
                recall_results,
                dataset_id=dataset_id,
                settings=settings,
            )
        )

    assert enriched[0]["source_type"] == "graph"
    assert enriched[0]["source"] == dataset_item
    assert enriched[0]["text"] == "remembered fact"


def test_mcp_recall_includes_source():
    from mcp_server import recall

    dataset_id = uuid4()
    user_id = uuid4()
    data_id = str(uuid4())
    profile = type(
        "Profile",
        (),
        {
            "id": user_id,
            "cognee_dataset_id": dataset_id,
            "cognee_dataset_name": "plexus_test",
        },
    )()
    dataset_item = {
        "id": data_id,
        "name": "notes.txt",
        "created_at": None,
        "updated_at": None,
        "extension": "txt",
        "mime_type": "text/plain",
        "raw_data_location": None,
        "dataset_id": str(dataset_id),
    }
    recall_results = [
        {
            "source": "graph",
            "text": "hello",
            "metadata": {"data_id": data_id},
        }
    ]

    with patch("mcp_server.get_settings") as mock_settings:
        mock_settings.return_value = Settings(
            COGNEE_API_KEY="test",
            COGNEE_SERVICE_URL="https://cognee.example",
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role",
        )
        with patch("mcp_server._require_mcp_profile", new=AsyncMock(return_value=profile)):
            with patch("mcp_server.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.recall = AsyncMock(return_value=recall_results)
                mock_ensure_client.return_value = mock_client
                with patch(
                    "mcp_server.enrich_recall_results_with_sources",
                    wraps=enrich_recall_results_with_sources,
                ) as mock_enrich:
                    with patch(
                        "recall_sources.CogneeDatasetProvisioner.list_data",
                        new=AsyncMock(return_value=[dataset_item]),
                    ):
                        payload = json.loads(asyncio.run(recall("hello")))

    assert payload[0]["source"] == dataset_item
    assert payload[0]["source_type"] == "graph"
    mock_enrich.assert_awaited_once()
