"""Anyone logged in can report a problem and see the reply."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import enforce_limit
from app.core.security import CurrentUser
from app.models import IssueReport
from app.schemas.api import Page
from app.schemas.reports import IssueIn, IssueOut
from app.services.reports import count_rows

router = APIRouter(tags=["Reported issues"])
Db = Annotated[AsyncSession, Depends(get_db)]
PAGE_SIZE = 10


@router.post("/issues", status_code=201)
async def report(body: IssueIn, user: CurrentUser, db: Db) -> IssueOut:
    await enforce_limit("issue", str(user.id), 5, 3600)
    issue = IssueReport(reporter_id=user.id, **body.model_dump())
    db.add(issue)
    await db.commit()
    await db.refresh(issue)
    return IssueOut.model_validate(issue, from_attributes=True)


@router.get("/me/issues")
async def my_issues(
    user: CurrentUser, db: Db, page: Annotated[int, Query(ge=1, le=10_000)] = 1
) -> Page[IssueOut]:
    query = select(IssueReport).where(IssueReport.reporter_id == user.id)
    rows = await db.scalars(
        query.order_by(IssueReport.created_at.desc(), IssueReport.id)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    items = [IssueOut.model_validate(issue, from_attributes=True) for issue in rows]
    return Page(items=items, total=await count_rows(db, query), page=page, page_size=PAGE_SIZE)
