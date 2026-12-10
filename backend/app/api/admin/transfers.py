"""Transfer requests with four-eyes approval (002 T049, contracts/api.md §Transfers)."""

from __future__ import annotations

import uuid
from datetime import datetime

from app.api.admin.paging import PageParams, page
from app.core.deps import admin_write_session, get_db, require_admin
from app.modules.admin.models import AdminUser
from app.modules.enrollment import transfers
from app.modules.enrollment.models import TransferRequest
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["admin-transfers"])
Admin = Depends(require_admin)
Write = Depends(admin_write_session)


class SubmitIn(BaseModel):
    source_enrollment_id: uuid.UUID
    target_curriculum_version_id: uuid.UUID
    reason: str


class ApproveIn(BaseModel):
    target_offering_term_id: uuid.UUID
    decision_reason: str | None = None


class RejectIn(BaseModel):
    decision_reason: str


class TransferOut(BaseModel):
    id: uuid.UUID
    source_enrollment_id: uuid.UUID
    target_curriculum_version_id: uuid.UUID
    target_offering_id: uuid.UUID | None
    target_offering_term_id: uuid.UUID | None
    status: str
    submitted_by: uuid.UUID
    decided_by: uuid.UUID | None
    reason: str
    decision_reason: str | None
    decided_at: datetime | None
    target_enrollment_id: uuid.UUID | None
    created_at: datetime


def _out(row: TransferRequest) -> TransferOut:
    return TransferOut(
        id=row.id,
        source_enrollment_id=row.source_enrollment_id,
        target_curriculum_version_id=row.target_curriculum_version_id,
        target_offering_id=row.target_offering_id,
        target_offering_term_id=row.target_offering_term_id,
        status=row.status,
        submitted_by=row.submitted_by,
        decided_by=row.decided_by,
        reason=row.reason,
        decision_reason=row.decision_reason,
        decided_at=row.decided_at,
        target_enrollment_id=row.target_enrollment_id,
        created_at=row.created_at,
    )


@router.get("/transfer-requests")
async def list_requests(
    status: str | None = None,
    params: PageParams = Depends(),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rows = await transfers.list_requests(session, status)
    return page(rows, params, text=lambda r: r.reason, render=_out)


@router.post("/transfer-requests", status_code=201, response_model=TransferOut)
async def submit(
    payload: SubmitIn, admin: AdminUser = Admin, session: AsyncSession = Write
) -> TransferOut:
    row = await transfers.submit(
        session,
        admin.user_id,
        source_enrollment_id=payload.source_enrollment_id,
        target_curriculum_version_id=payload.target_curriculum_version_id,
        reason=payload.reason,
    )
    await session.flush()
    return _out(row)


@router.post("/transfer-requests/{request_id}/approve")
async def approve(
    request_id: uuid.UUID,
    payload: ApproveIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> dict:
    request, source, target = await transfers.approve(
        session,
        admin.user_id,
        request_id,
        target_offering_term_id=payload.target_offering_term_id,
        decision_reason=payload.decision_reason,
    )
    return {
        "request": {
            "id": str(request.id),
            "status": request.status,
            "decided_by": str(request.decided_by),
            "decided_at": request.decided_at.isoformat() if request.decided_at else None,
        },
        "source_enrollment": {"id": str(source.id), "status": source.status},
        "target_enrollment": {
            "id": str(target.id),
            "status": target.status,
            "offering_id": str(target.offering_id),
            "active_offering_term_id": str(target.active_offering_term_id),
        },
    }


@router.post("/transfer-requests/{request_id}/reject", response_model=TransferOut)
async def reject(
    request_id: uuid.UUID,
    payload: RejectIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> TransferOut:
    return _out(await transfers.reject(session, admin.user_id, request_id, payload.decision_reason))
