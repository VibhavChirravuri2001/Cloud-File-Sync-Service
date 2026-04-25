import hashlib
import shutil
from pathlib import Path


def normalize_folder_path(parent_path: str, name: str) -> str:
    clean_name = name.strip().strip("/")
    if not clean_name:
        return parent_path or "/"
    if parent_path in ("", "/"):
        return f"/{clean_name}"
    return f"{parent_path.rstrip('/')}/{clean_name}"


def normalize_file_path(folder_path: str, file_name: str) -> str:
    return normalize_folder_path(folder_path, file_name)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_version(root: Path, file_id: str, version_number: int, filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix
    target_dir = root / file_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"v{version_number}{suffix}"
    target.write_bytes(data)
    return str(target)


def session_dir(root: Path, upload_id: str) -> Path:
    path = root / upload_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_chunk(root: Path, upload_id: str, chunk_index: int, data: bytes) -> Path:
    target = session_dir(root, upload_id) / f"{chunk_index:06d}.part"
    target.write_bytes(data)
    return target


def combine_chunks(root: Path, upload_id: str, total_chunks: int) -> bytes:
    directory = session_dir(root, upload_id)
    chunks = [directory / f"{index:06d}.part" for index in range(total_chunks)]
    missing = [path.name for path in chunks if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing chunks: {', '.join(missing)}")
    data = b"".join(path.read_bytes() for path in chunks)
    shutil.rmtree(directory, ignore_errors=True)
    return data
