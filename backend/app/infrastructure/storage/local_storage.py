import os
from pathlib import Path
from uuid import UUID


def _get_storage_root() -> Path:
    configured_root = os.getenv("KNOWLEDGEHUB_STORAGE_ROOT")

    if configured_root:
        return Path(configured_root).expanduser().resolve()

    # Local development:
    # backend/app/infrastructure/storage/local_storage.py
    # -> knowledge-hub/storage
    project_root = Path(__file__).resolve().parents[4]

    return (project_root / "storage").resolve()


STORAGE_ROOT = _get_storage_root()


class LocalStorage:
    """
    Local filesystem storage.

    Files are stored using a tenant-aware hierarchy:

        storage/
        └── tenants/
            └── <tenant_id>/
                └── knowledge-bases/
                    └── <knowledge_base_id>/
                        └── <document_id>.pdf
    """

    def __init__(self) -> None:
        self.base_path = STORAGE_ROOT

    # =========================================================
    # BUILD KEY
    # =========================================================

    def build_key(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        extension: str,
    ) -> str:
        """
        Build a safe storage key.

        Only a simple file extension is accepted.
        """

        extension = extension.strip().lower()

        if not extension:
            raise ValueError("File extension cannot be empty")

        if not extension.startswith("."):
            extension = f".{extension}"

        extension_body = extension[1:]

        if not extension_body or not extension_body.isalnum():
            raise ValueError("Invalid file extension")

        return f"tenants/{tenant_id}/knowledge-bases/{knowledge_base_id}/{document_id}{extension}"

    # =========================================================
    # RESOLVE
    # =========================================================

    def resolve(
        self,
        storage_key: str,
    ) -> Path:
        """
        Resolve a storage key safely inside STORAGE_ROOT.
        """

        if not storage_key:
            raise ValueError("Storage key cannot be empty")

        path = (self.base_path / storage_key).resolve()

        try:
            path.relative_to(self.base_path)
        except ValueError as exc:
            raise ValueError("Storage key resolves outside storage root") from exc

        return path

    # =========================================================
    # SAVE
    # =========================================================

    async def save(
        self,
        file_content: bytes,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        extension: str,
    ) -> str:
        """
        Save a file and return its storage key.
        """

        if not file_content:
            raise ValueError("File content cannot be empty")

        storage_key = self.build_key(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            extension=extension,
        )

        file_path = self.resolve(storage_key)

        file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        file_path.write_bytes(file_content)

        return storage_key

    # =========================================================
    # EXISTS
    # =========================================================

    async def exists(
        self,
        storage_key: str,
    ) -> bool:
        """
        Check whether a stored file exists.
        """

        return self.resolve(storage_key).is_file()

    # =========================================================
    # GET PATH
    # =========================================================

    async def get_path(
        self,
        storage_key: str,
    ) -> Path:
        """
        Return the path of an existing stored file.
        """

        path = self.resolve(storage_key)

        if not path.is_file():
            raise FileNotFoundError(f"Stored file not found: {storage_key}")

        return path

    # =========================================================
    # DELETE
    # =========================================================

    async def delete(
        self,
        storage_key: str,
    ) -> None:
        """
        Delete a stored file if it exists.
        """

        file_path = self.resolve(storage_key)

        if file_path.is_file():
            file_path.unlink()
