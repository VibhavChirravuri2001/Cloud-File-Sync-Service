# API Examples

## Upload a File

```bash
curl -X POST http://localhost:8000/files/upload \
  -F "folder_id=<root-folder-id>" \
  -F "user_id=<user-id>" \
  -F "file=@resume.pdf"
```

## Detect a Sync Conflict

```bash
curl -X POST http://localhost:8000/files/<file-id>/sync \
  -H "Content-Type: application/json" \
  -d '{"client_base_version": 3, "new_content_hash": "abc123"}'
```

Conflict response:

```json
{
  "status": "conflict",
  "server_version": 4,
  "client_base_version": 3,
  "message": "File was updated by another client"
}
```

## Resumable Upload

```bash
curl -X POST http://localhost:8000/uploads/start \
  -H "Content-Type: application/json" \
  -d '{"file_name":"project.docx","folder_id":"<folder-id>","user_id":"<user-id>","total_chunks":2}'

curl -X POST http://localhost:8000/uploads/<upload-id>/chunk \
  -F "chunk_index=0" \
  -F "chunk=@part-0.bin"

curl -X POST http://localhost:8000/uploads/<upload-id>/complete
```

## Sync Change Feed

```bash
curl "http://localhost:8000/sync/changes?since=2026-04-25T10:30:00Z"
```
