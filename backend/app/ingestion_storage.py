import hashlib
import os
from pathlib import Path
from uuid import UUID


def store_upload(root: Path, storage_id: UUID, data: bytes) -> str:
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = f"{storage_id.hex}.csv"
    target = root / name
    with target.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    return name


def read_upload(root: Path, key: str, file_hash: str, limit: int) -> bytes:
    if not key.endswith(".csv") or UUID(hex=key[:-4]).hex + ".csv" != key:
        raise ValueError("invalid storage key")
    with (root / key).open("rb") as file:
        data = file.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != file_hash:
        raise ValueError("upload checksum mismatch")
    return data
