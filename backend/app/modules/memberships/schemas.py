from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.modules.memberships.models import MembershipRole


class MembershipCreate(BaseModel):
    tenant_id: UUID
    user_id: UUID
    role: MembershipRole = MembershipRole.MEMBER


class MembershipUpdate(BaseModel):
    role: MembershipRole


class MembershipResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    tenant_id: UUID
    user_id: UUID
    role: MembershipRole
    created_at: datetime
    updated_at: datetime
