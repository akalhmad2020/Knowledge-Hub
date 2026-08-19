from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentCreate(BaseModel):
    knowledge_base_id: UUID
    filename: str
    storage_key: str
    content_type: str
    file_size: int


class DocumentResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    tenant_id: UUID
    knowledge_base_id: UUID
    uploaded_by: UUID
    filename: str
    storage_key: str
    content_type: str
    file_size: int
    status: str
    error_message: str | None = None
