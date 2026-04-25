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

## Local Development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
docker compose up -d postgres redis minio
uvicorn backend.app.main:app --reload
```

The frontend will live in `frontend/` and run separately with Vite.

## Current Status

This repository is being built in staged commits so the implementation history reads like a real project evolution.
