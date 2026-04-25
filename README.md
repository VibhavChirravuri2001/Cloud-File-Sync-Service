# Cloud File Sync Service

Backend-first cloud file sync system inspired by OneDrive file lifecycle behavior: upload, update, delete, restore, share, version, and sync files while tracking metadata, permissions, audit logs, and reliability metrics.

## Problem Statement

Cloud sync systems need more than raw file storage. They need durable metadata, folder hierarchy, optimistic concurrency, resumable uploads, soft delete, permission checks, sync feeds, and telemetry that explains whether clients are healthy. This project demonstrates those service-level concerns with a FastAPI backend, PostgreSQL schema, Redis-ready job/status caching, local object storage, and a React operations UI.

## Architecture

```mermaid
flowchart LR
  Client["Web / Sync Client"] --> API["FastAPI API"]
  API --> DB[("PostgreSQL metadata")]
  API --> Redis[("Redis status cache")]
  API --> Objects["Local object storage / S3-compatible folder"]
  API --> Metrics["Structured logs + /metrics"]
  API --> Worker["Background task hooks"]
  Worker --> DB
  Worker --> Redis
```

## Planned Feature Set

- Users, workspaces, folders, files, versions, permissions, audit logs
- Normal uploads with content hashes and immutable version records
- Conflict detection for multi-client sync based on base version numbers
- Resumable chunked uploads with session status
- Soft delete, recycle bin, and restore flows
- Shared-with-me and file permission APIs
- Sync change feed using `GET /sync/changes?since=...`
- Prometheus-style JSON metrics for uploads, failures, conflicts, restores, and latency
- React pages for dashboard, file browser, upload, file detail, and monitoring

## Implemented API Surface

- `GET /bootstrap`
- `POST /folders`
- `GET /folders/{folder_id}/children`
- `POST /files/upload`
- `GET /files/{file_id}`
- `GET /files/{file_id}/versions`
- `POST /files/{file_id}/restore/{version_id}`
- `POST /files/{file_id}/sync`
- `DELETE /files/{file_id}`
- `POST /files/{file_id}/restore`
- `GET /recycle-bin`
- `POST /files/{file_id}/share`
- `GET /files/shared-with-me`
- `POST /uploads/start`
- `POST /uploads/{upload_id}/chunk`
- `POST /uploads/{upload_id}/complete`
- `GET /uploads/{upload_id}/status`
- `GET /sync/changes?since=...`
- `GET /audit/{file_id}`
- `GET /metrics`
- `GET /dashboard`

## Local Development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
docker compose up -d postgres redis minio
uvicorn backend.app.main:app --reload
```

Run the frontend:

```powershell
cd frontend
npm install
npm run dev
```

## GitHub Pages

The React console is configured for GitHub Pages at:

```text
https://vibhavchirravuri2001.github.io/Cloud-File-Sync-Service/
```

The workflow in `.github/workflows/pages.yml` builds `frontend/` and publishes the Vite `dist/` artifact to the `gh-pages` branch whenever `main` is pushed. In repository settings, set Pages to deploy from the `gh-pages` branch at `/`.

Because GitHub Pages is static hosting, the UI automatically falls back to demo data when a live FastAPI backend is not reachable.

To connect Pages to a deployed backend, add a repository variable named `VITE_API_BASE` in GitHub with the public API URL, then rerun the Pages workflow.

## API Examples

Upload a file:

```bash
curl -X POST http://localhost:8000/files/upload \
  -F "folder_id=<root-folder-id>" \
  -F "user_id=<user-id>" \
  -F "file=@resume.pdf"
```

Conflict detection:

```json
{
  "client_base_version": 3,
  "new_content_hash": "abc123"
}
```

If the server is already at version 4:

```json
{
  "status": "conflict",
  "server_version": 4,
  "client_base_version": 3,
  "message": "File was updated by another client"
}
```

More examples are in [docs/api-examples.md](docs/api-examples.md).

## Database Schema

The service includes SQLAlchemy models for:

- `users`
- `workspaces`
- `folders`
- `files`
- `file_versions`
- `file_permissions`
- `upload_sessions`
- `sync_events`
- `audit_logs`

Schema notes are in [docs/database-schema.md](docs/database-schema.md).

## Screenshots

The React app includes dashboard, file browser, upload, detail, and monitoring views. Suggested screenshot coverage is listed in [docs/screenshots.md](docs/screenshots.md).

## Testing

```powershell
python -m pip install -e ".[dev]"
pytest tests
```

Coverage focuses on the most resume-relevant flows:

- normal upload and version creation
- conflict detection
- soft delete, recycle bin, and restore
- resumable upload chunk assembly

## Metrics

`GET /metrics` returns JSON telemetry:

```json
{
  "uploads_total": 120,
  "failed_uploads": 3,
  "avg_upload_latency_ms": 240,
  "downloads_total": 18,
  "avg_download_latency_ms": 91,
  "conflicts_detected": 7,
  "restore_operations": 4,
  "background_job_failures": 0,
  "cache_hit_rate": 0.82
}
```

## Limitations and Future Improvements

- Replace demo bootstrap identity with real authentication and authorization middleware.
- Add MinIO/S3 object storage adapter while keeping the local storage adapter for tests.
- Move chunk assembly and virus/content scanning into background workers.
- Add optimistic locking at the database transaction layer for high concurrency.
- Emit Prometheus text format in addition to the JSON metrics endpoint.
- Add browser-level UI tests and generated screenshots in CI.

## Current Status

The repository is built in staged commits so the implementation history reads like a real project evolution.
