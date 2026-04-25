from datetime import datetime

from pydantic import BaseModel, Field


class FolderCreate(BaseModel):
    workspace_id: str
    parent_folder_id: str | None = None
    name: str = Field(min_length=1, max_length=255)


class FolderOut(BaseModel):
    id: str
    workspace_id: str
    parent_folder_id: str | None
    name: str
    path: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FileOut(BaseModel):
    id: str
    workspace_id: str
    folder_id: str
    owner_id: str
    name: str
    path: str
    current_version_id: str | None
    size_bytes: int
    content_hash: str
    is_deleted: bool
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime
    version_number: int | None = None

    model_config = {"from_attributes": True}


class FileVersionOut(BaseModel):
    id: str
    file_id: str
    version_number: int
    storage_path: str
    size_bytes: int
    content_hash: str
    created_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SyncRequest(BaseModel):
    client_base_version: int
    new_content_hash: str


class ShareRequest(BaseModel):
    user_id: str
    permission_type: str = Field(pattern="^(owner|viewer|editor)$")


class UploadStartRequest(BaseModel):
    file_name: str
    folder_id: str
    user_id: str
    total_chunks: int = Field(gt=0)


class UploadSessionOut(BaseModel):
    id: str
    file_name: str
    folder_id: str
    user_id: str
    total_chunks: int
    uploaded_chunks: int
    status: str
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}
