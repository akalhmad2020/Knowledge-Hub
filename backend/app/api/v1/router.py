from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.chat.router import router as chat_router
from app.modules.document_processing.router import (
    router as document_processing_router,
)
from app.modules.documents.router import router as documents_router
from app.modules.knowledge_bases.router import (
    router as knowledge_bases_router,
)
from app.modules.memberships.router import router as memberships_router
from app.modules.rag.router import router as rag_router
from app.modules.tenants.router import router as tenants_router
from app.modules.users.router import router as users_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(tenants_router)
router.include_router(knowledge_bases_router)
router.include_router(documents_router)
router.include_router(users_router)
router.include_router(document_processing_router)
router.include_router(memberships_router)
router.include_router(rag_router)
router.include_router(chat_router)
