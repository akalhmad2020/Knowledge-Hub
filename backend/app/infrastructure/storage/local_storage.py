from pathlib import Path
from uuid import UUID


PROJECT_ROOT = Path(__file__).resolve().parents[4]
STORAGE_ROOT = (PROJECT_ROOT / "storage").resolve()


class LocalStorage:
    def __init__(self) -> None:
        self.base_path = STORAGE_ROOT

    def build_key(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        extension: str,
    ) -> str:
        extension = extension.lower().strip()

        if not extension:
            raise ValueError("File extension cannot be empty")

        if not extension.startswith("."):
            extension = f".{extension}"

        return (
            f"tenants/"
            f"{tenant_id}/"
            f"knowledge-bases/"
            f"{knowledge_base_id}/"
            f"{document_id}{extension}"
        )

    def resolve(self, storage_key: str) -> Path:
        if not storage_key:
            raise ValueError("Storage key cannot be empty")

        path = (self.base_path / storage_key).resolve()

        try:
            path.relative_to(self.base_path)
        except ValueError as exc:
            raise ValueError(
                "Storage key resolves outside storage root"
            ) from exc

        return path

    async def save(
        self,
        file_content: bytes,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        extension: str,
    ) -> str:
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

    async def exists(
        self,
        storage_key: str,
    ) -> bool:
        return self.resolve(storage_key).is_file()

    async def get_path(
        self,
        storage_key: str,
    ) -> Path:
        path = self.resolve(storage_key)

        if not path.is_file():
            raise FileNotFoundError(
                f"Stored file not found: {storage_key}"
            )

        return path

    async def delete(
        self,
        storage_key: str,
    ) -> None:
        file_path = self.resolve(storage_key)

        if file_path.is_file():
            file_path.unlink()