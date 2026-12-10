"""Admin API (002). Every route requires an active admin (FR-001/002)."""

from __future__ import annotations

from app.api.admin import audit, enrollments, identity, reference, transfers, versions
from app.core.deps import require_admin
from fastapi import APIRouter, Depends

admin_router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])
admin_router.include_router(identity.router)
admin_router.include_router(audit.router)
admin_router.include_router(reference.router)
admin_router.include_router(versions.router)
admin_router.include_router(enrollments.router)
admin_router.include_router(transfers.router)

__all__ = ["admin_router"]
