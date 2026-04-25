# Database Schema

The service models a OneDrive-style file lifecycle:

- `users`: identity records for owners and collaborators
- `workspaces`: logical storage spaces owned by users
- `folders`: hierarchical folder paths scoped to a workspace
- `files`: current file metadata, deletion state, current version pointer
- `file_versions`: immutable content versions with storage path and hash
- `file_permissions`: owner, viewer, and editor grants
- `upload_sessions`: resumable upload status and chunk counts
- `sync_events`: change feed records for client polling
- `audit_logs`: user-facing lifecycle events and metadata

SQLite is the default local fallback for quick development and tests. The production-style configuration uses PostgreSQL through `DATABASE_URL`.
