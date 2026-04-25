import json
from contextlib import asynccontextmanager
from datetime import datetime

import structlog
from fastapi import Depends, FastAPI, File as UploadFormFile, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import Base, SessionLocal, engine, get_db
from backend.app.models import (
    AuditLog,
    File,
    FilePermission,
    FileVersion,
    Folder,
    SyncEvent,
    UploadSession,
    User,
    Workspace,
    now_utc,
)
from backend.app.schemas import (
    FileOut,
    FileVersionOut,
    FolderCreate,
    FolderOut,
    ShareRequest,
    SyncRequest,
    UploadSessionOut,
    UploadStartRequest,
)
from backend.app.storage import (
    combine_chunks,
    normalize_file_path,
    normalize_folder_path,
    sha256_bytes,
    write_chunk,
    write_version,
)
from backend.app.telemetry import latency_timer, metrics

logger = structlog.get_logger()
settings = get_settings()


def initialize_app_state() -> None:
    Base.metadata.create_all(bind=engine)
    settings.object_storage_root.mkdir(parents=True, exist_ok=True)
    settings.upload_staging_root.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        seed_demo_workspace(db)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_app_state()
    yield


app = FastAPI(title="Cloud File Sync Service", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def seed_demo_workspace(db: Session) -> None:
    if db.scalar(select(User).limit(1)):
        return
    user = User(name="Vibhav Chirravuri", email="vibhav@example.com")
    db.add(user)
    db.flush()
    workspace = Workspace(name="personal", owner_id=user.id)
    db.add(workspace)
    db.flush()
    root = Folder(workspace_id=workspace.id, parent_folder_id=None, name="/", path="/")
    db.add(root)
    db.commit()


def audit(db: Session, user_id: str, action: str, file_id: str | None, metadata: dict) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            file_id=file_id,
            metadata_json=json.dumps(metadata, sort_keys=True),
        )
    )


def sync_event(
    db: Session, workspace_id: str, file_id: str, event_type: str, version_number: int | None
) -> None:
    db.add(
        SyncEvent(
            workspace_id=workspace_id,
            file_id=file_id,
            event_type=event_type,
            version_number=version_number,
        )
    )


def current_version(db: Session, file: File) -> FileVersion | None:
    if not file.current_version_id:
        return None
    return db.get(FileVersion, file.current_version_id)


def next_version_number(db: Session, file_id: str) -> int:
    value = db.scalar(select(func.max(FileVersion.version_number)).where(FileVersion.file_id == file_id))
    return (value or 0) + 1


def attach_version(
    db: Session, file: File, user_id: str, filename: str, data: bytes, content_hash: str | None = None
) -> FileVersion:
    version_number = next_version_number(db, file.id)
    digest = content_hash or sha256_bytes(data)
    storage_path = write_version(settings.object_storage_root, file.id, version_number, filename, data)
    version = FileVersion(
        file_id=file.id,
        version_number=version_number,
        storage_path=storage_path,
        size_bytes=len(data),
        content_hash=digest,
        created_by=user_id,
    )
    db.add(version)
    db.flush()
    file.current_version_id = version.id
    file.size_bytes = len(data)
    file.content_hash = digest
    file.is_deleted = False
    file.deleted_at = None
    file.updated_at = now_utc()
    sync_event(db, file.workspace_id, file.id, "updated", version_number)
    audit(db, user_id, "file.version_created", file.id, {"version": version_number})
    return version


def file_out(db: Session, file: File) -> FileOut:
    version = current_version(db, file)
    payload = FileOut.model_validate(file)
    payload.version_number = version.version_number if version else None
    return payload


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/bootstrap")
def bootstrap(db: Session = Depends(get_db)) -> dict[str, str]:
    user = db.scalar(select(User).limit(1))
    workspace = db.scalar(select(Workspace).limit(1))
    root = db.scalar(select(Folder).where(Folder.workspace_id == workspace.id, Folder.path == "/"))
    return {"user_id": user.id, "workspace_id": workspace.id, "root_folder_id": root.id}


@app.post("/folders", response_model=FolderOut)
def create_folder(payload: FolderCreate, db: Session = Depends(get_db)) -> Folder:
    parent = None
    if payload.parent_folder_id:
        parent = db.get(Folder, payload.parent_folder_id)
        if not parent:
            raise HTTPException(status_code=404, detail="Parent folder not found")
    parent_path = parent.path if parent else "/"
    path = normalize_folder_path(parent_path, payload.name)
    existing = db.scalar(
        select(Folder).where(Folder.workspace_id == payload.workspace_id, Folder.path == path)
    )
    if existing:
        return existing
    folder = Folder(
        workspace_id=payload.workspace_id,
        parent_folder_id=payload.parent_folder_id,
        name=payload.name,
        path=path,
    )
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return folder


@app.get("/folders/{folder_id}/children")
def folder_children(folder_id: str, db: Session = Depends(get_db)) -> dict[str, list]:
    folder = db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    folders = db.scalars(select(Folder).where(Folder.parent_folder_id == folder_id)).all()
    files = db.scalars(select(File).where(File.folder_id == folder_id, File.is_deleted.is_(False))).all()
    return {"folders": folders, "files": [file_out(db, file) for file in files]}


@app.post("/files/upload", response_model=FileOut)
async def upload_file(
    folder_id: str = Form(...),
    user_id: str = Form(...),
    file: UploadFile = UploadFormFile(...),
    db: Session = Depends(get_db),
) -> FileOut:
    folder = db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    data = await file.read()
    with latency_timer(metrics.upload_latency_samples_ms):
        try:
            existing = db.scalar(
                select(File).where(
                    File.workspace_id == folder.workspace_id,
                    File.folder_id == folder.id,
                    File.name == file.filename,
                )
            )
            if existing:
                target = existing
            else:
                target = File(
                    workspace_id=folder.workspace_id,
                    folder_id=folder.id,
                    owner_id=user_id,
                    name=file.filename or "upload.bin",
                    path=normalize_file_path(folder.path, file.filename or "upload.bin"),
                )
                db.add(target)
                db.flush()
                db.add(
                    FilePermission(file_id=target.id, user_id=user_id, permission_type="owner")
                )
            attach_version(db, target, user_id, target.name, data)
            db.commit()
            db.refresh(target)
            metrics.uploads_total += 1
            logger.info("file_uploaded", file_id=target.id, size_bytes=len(data))
            return file_out(db, target)
        except Exception:
            db.rollback()
            metrics.failed_uploads += 1
            logger.exception("file_upload_failed")
            raise


@app.get("/files/{file_id}", response_model=FileOut)
def get_file(file_id: str, db: Session = Depends(get_db)) -> FileOut:
    file = db.get(File, file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    return file_out(db, file)


@app.get("/files/{file_id}/versions", response_model=list[FileVersionOut])
def list_versions(file_id: str, db: Session = Depends(get_db)) -> list[FileVersion]:
    file = db.get(File, file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    return db.scalars(
        select(FileVersion).where(FileVersion.file_id == file_id).order_by(FileVersion.version_number)
    ).all()


@app.post("/files/{file_id}/restore/{version_id}", response_model=FileOut)
def restore_version(file_id: str, version_id: str, db: Session = Depends(get_db)) -> FileOut:
    file = db.get(File, file_id)
    version = db.get(FileVersion, version_id)
    if not file or not version or version.file_id != file_id:
        raise HTTPException(status_code=404, detail="File or version not found")
    file.current_version_id = version.id
    file.size_bytes = version.size_bytes
    file.content_hash = version.content_hash
    file.is_deleted = False
    file.deleted_at = None
    file.updated_at = now_utc()
    sync_event(db, file.workspace_id, file.id, "restored", version.version_number)
    audit(db, version.created_by, "file.version_restored", file.id, {"version": version.version_number})
    metrics.restore_operations += 1
    db.commit()
    db.refresh(file)
    return file_out(db, file)


@app.post("/files/{file_id}/sync")
def sync_file(file_id: str, payload: SyncRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    file = db.get(File, file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    version = current_version(db, file)
    server_version = version.version_number if version else 0
    if payload.client_base_version != server_version:
        metrics.conflicts_detected += 1
        sync_event(db, file.workspace_id, file.id, "conflict", server_version)
        db.commit()
        return {
            "status": "conflict",
            "server_version": server_version,
            "client_base_version": payload.client_base_version,
            "message": "File was updated by another client",
        }
    return {
        "status": "accepted",
        "server_version": server_version,
        "client_base_version": payload.client_base_version,
        "new_content_hash": payload.new_content_hash,
    }


@app.delete("/files/{file_id}", response_model=FileOut)
def soft_delete_file(file_id: str, db: Session = Depends(get_db)) -> FileOut:
    file = db.get(File, file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    file.is_deleted = True
    file.deleted_at = now_utc()
    sync_event(db, file.workspace_id, file.id, "deleted", None)
    audit(db, file.owner_id, "file.deleted", file.id, {})
    db.commit()
    db.refresh(file)
    return file_out(db, file)


@app.post("/files/{file_id}/restore", response_model=FileOut)
def restore_deleted_file(file_id: str, db: Session = Depends(get_db)) -> FileOut:
    file = db.get(File, file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    file.is_deleted = False
    file.deleted_at = None
    file.updated_at = now_utc()
    version = current_version(db, file)
    sync_event(db, file.workspace_id, file.id, "restored", version.version_number if version else None)
    audit(db, file.owner_id, "file.restored", file.id, {})
    metrics.restore_operations += 1
    db.commit()
    db.refresh(file)
    return file_out(db, file)


@app.get("/recycle-bin", response_model=list[FileOut])
def recycle_bin(db: Session = Depends(get_db)) -> list[FileOut]:
    return [file_out(db, file) for file in db.scalars(select(File).where(File.is_deleted.is_(True))).all()]


@app.post("/files/{file_id}/share")
def share_file(file_id: str, payload: ShareRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    file = db.get(File, file_id)
    if not file:
        raise HTTPException(status_code=404, detail="File not found")
    permission = db.scalar(
        select(FilePermission).where(
            FilePermission.file_id == file_id, FilePermission.user_id == payload.user_id
        )
    )
    if permission:
        permission.permission_type = payload.permission_type
    else:
        permission = FilePermission(
            file_id=file_id, user_id=payload.user_id, permission_type=payload.permission_type
        )
        db.add(permission)
    audit(db, file.owner_id, "file.shared", file.id, payload.model_dump())
    db.commit()
    return {"status": "shared", "permission_type": permission.permission_type}


@app.get("/files/shared-with-me", response_model=list[FileOut])
def shared_with_me(user_id: str, db: Session = Depends(get_db)) -> list[FileOut]:
    rows = db.scalars(
        select(File)
        .join(FilePermission, FilePermission.file_id == File.id)
        .where(FilePermission.user_id == user_id, FilePermission.permission_type != "owner")
    ).all()
    return [file_out(db, file) for file in rows]


@app.post("/uploads/start", response_model=UploadSessionOut)
def start_upload(payload: UploadStartRequest, db: Session = Depends(get_db)) -> UploadSession:
    if not db.get(Folder, payload.folder_id):
        raise HTTPException(status_code=404, detail="Folder not found")
    session = UploadSession(**payload.model_dump(), status="started")
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@app.post("/uploads/{upload_id}/chunk", response_model=UploadSessionOut)
async def upload_chunk(
    upload_id: str,
    chunk_index: int = Form(...),
    chunk: UploadFile = UploadFormFile(...),
    db: Session = Depends(get_db),
) -> UploadSession:
    session = db.get(UploadSession, upload_id)
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")
    if chunk_index < 0 or chunk_index >= session.total_chunks:
        raise HTTPException(status_code=400, detail="Chunk index out of range")
    write_chunk(settings.upload_staging_root, upload_id, chunk_index, await chunk.read())
    session.uploaded_chunks = min(session.total_chunks, session.uploaded_chunks + 1)
    session.status = "uploading" if session.uploaded_chunks < session.total_chunks else "ready"
    db.commit()
    db.refresh(session)
    return session


@app.post("/uploads/{upload_id}/complete", response_model=FileOut)
def complete_upload(upload_id: str, db: Session = Depends(get_db)) -> FileOut:
    session = db.get(UploadSession, upload_id)
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")
    folder = db.get(Folder, session.folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
    try:
        data = combine_chunks(settings.upload_staging_root, upload_id, session.total_chunks)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    existing = db.scalar(
        select(File).where(
            File.workspace_id == folder.workspace_id,
            File.folder_id == folder.id,
            File.name == session.file_name,
        )
    )
    target = existing or File(
        workspace_id=folder.workspace_id,
        folder_id=folder.id,
        owner_id=session.user_id,
        name=session.file_name,
        path=normalize_file_path(folder.path, session.file_name),
    )
    db.add(target)
    db.flush()
    if not existing:
        db.add(FilePermission(file_id=target.id, user_id=session.user_id, permission_type="owner"))
    attach_version(db, target, session.user_id, session.file_name, data)
    session.status = "completed"
    session.completed_at = now_utc()
    metrics.uploads_total += 1
    db.commit()
    db.refresh(target)
    return file_out(db, target)


@app.get("/uploads/{upload_id}/status", response_model=UploadSessionOut)
def upload_status(upload_id: str, db: Session = Depends(get_db)) -> UploadSession:
    session = db.get(UploadSession, upload_id)
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")
    return session


@app.get("/sync/changes")
def sync_changes(since: datetime, db: Session = Depends(get_db)) -> dict[str, list[dict[str, object]]]:
    events = db.scalars(select(SyncEvent).where(SyncEvent.created_at > since)).all()
    return {
        "changes": [
            {
                "file_id": event.file_id,
                "change_type": event.event_type,
                "version": event.version_number,
                "updated_at": event.created_at.isoformat(),
            }
            for event in events
        ]
    }


@app.get("/audit/{file_id}")
def audit_for_file(file_id: str, db: Session = Depends(get_db)) -> dict[str, list[dict[str, object]]]:
    entries = db.scalars(
        select(AuditLog).where(AuditLog.file_id == file_id).order_by(AuditLog.created_at.desc())
    ).all()
    return {
        "audit_log": [
            {
                "id": entry.id,
                "user_id": entry.user_id,
                "action": entry.action,
                "metadata": json.loads(entry.metadata_json),
                "created_at": entry.created_at.isoformat(),
            }
            for entry in entries
        ]
    }


@app.get("/metrics")
def metrics_endpoint() -> dict[str, float | int]:
    return metrics.snapshot()


@app.get("/dashboard")
def dashboard(db: Session = Depends(get_db)) -> dict[str, object]:
    total_files = db.scalar(select(func.count(File.id)).where(File.is_deleted.is_(False))) or 0
    failed_syncs = db.scalar(select(func.count(SyncEvent.id)).where(SyncEvent.event_type == "conflict")) or 0
    recent = db.scalars(select(SyncEvent).order_by(SyncEvent.created_at.desc()).limit(10)).all()
    return {
        "total_files": total_files,
        "failed_syncs": failed_syncs,
        "metrics": metrics.snapshot(),
        "recent_changes": [
            {
                "file_id": event.file_id,
                "change_type": event.event_type,
                "version": event.version_number,
                "updated_at": event.created_at.isoformat(),
            }
            for event in recent
        ],
    }
