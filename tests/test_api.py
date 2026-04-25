import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_cloud_file_sync.db"
os.environ["OBJECT_STORAGE_ROOT"] = "storage/test-objects"
os.environ["UPLOAD_STAGING_ROOT"] = "storage/test-uploads"

Path("test_cloud_file_sync.db").unlink(missing_ok=True)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402


def test_upload_creates_versions_and_detects_conflict() -> None:
    with TestClient(app) as client:
        bootstrap = client.get("/bootstrap").json()

        first = client.post(
            "/files/upload",
            data={"folder_id": bootstrap["root_folder_id"], "user_id": bootstrap["user_id"]},
            files={"file": ("resume.pdf", b"version one", "application/pdf")},
        )
        assert first.status_code == 200
        file = first.json()
        assert file["version_number"] == 1

        second = client.post(
            "/files/upload",
            data={"folder_id": bootstrap["root_folder_id"], "user_id": bootstrap["user_id"]},
            files={"file": ("resume.pdf", b"version two", "application/pdf")},
        )
        assert second.status_code == 200
        updated = second.json()
        assert updated["id"] == file["id"]
        assert updated["version_number"] == 2

        versions = client.get(f"/files/{file['id']}/versions").json()
        assert [version["version_number"] for version in versions] == [1, 2]

        conflict = client.post(
            f"/files/{file['id']}/sync",
            json={"client_base_version": 1, "new_content_hash": "abc123"},
        )
        assert conflict.status_code == 200
        assert conflict.json()["status"] == "conflict"
        assert conflict.json()["server_version"] == 2


def test_soft_delete_recycle_bin_and_restore() -> None:
    with TestClient(app) as client:
        bootstrap = client.get("/bootstrap").json()
        uploaded = client.post(
            "/files/upload",
            data={"folder_id": bootstrap["root_folder_id"], "user_id": bootstrap["user_id"]},
            files={"file": ("notes.txt", b"notes", "text/plain")},
        ).json()

        deleted = client.delete(f"/files/{uploaded['id']}")
        assert deleted.status_code == 200
        assert deleted.json()["is_deleted"] is True

        recycle_bin = client.get("/recycle-bin").json()
        assert any(file["id"] == uploaded["id"] for file in recycle_bin)

        restored = client.post(f"/files/{uploaded['id']}/restore")
        assert restored.status_code == 200
        assert restored.json()["is_deleted"] is False


def test_resumable_upload_combines_chunks() -> None:
    with TestClient(app) as client:
        bootstrap = client.get("/bootstrap").json()
        session = client.post(
            "/uploads/start",
            json={
                "file_name": "project.docx",
                "folder_id": bootstrap["root_folder_id"],
                "user_id": bootstrap["user_id"],
                "total_chunks": 2,
            },
        )
        assert session.status_code == 200
        upload_id = session.json()["id"]

        for index, chunk in enumerate([b"hello ", b"world"]):
            response = client.post(
                f"/uploads/{upload_id}/chunk",
                data={"chunk_index": str(index)},
                files={"chunk": ("chunk.bin", chunk, "application/octet-stream")},
            )
            assert response.status_code == 200

        completed = client.post(f"/uploads/{upload_id}/complete")
        assert completed.status_code == 200
        file = completed.json()
        assert file["name"] == "project.docx"
        assert file["size_bytes"] == len(b"hello world")

        status = client.get(f"/uploads/{upload_id}/status").json()
        assert status["status"] == "completed"
