"""What administrators watch: theatres, movies, shows, bookings, decisions and reports."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import Admin, require_admin
from app.models import (
    AuditLog,
    Booking,
    BookingSeat,
    City,
    IssueReport,
    Movie,
    MovieReview,
    Screen,
    SeatSaleStatus,
    Show,
    Theatre,
    TheatreMovie,
    User,
    UserRole,
    VendorProfile,
)
from app.schemas.api import Page
from app.schemas.reports import (
    ActivityOut,
    AdminBooking,
    AdminIssue,
    AdminMovie,
    AdminShow,
    AdminTheatre,
    AnalyticsOut,
    Days,
    IssueState,
    IssueUpdate,
    ShowsWhen,
    SoldState,
)
from app.schemas.vendor import MovieIn, MovieOut
from app.services import movies, reports
from app.services.owned import NOT_CANCELLED, UPCOMING, missing

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])
Db = Annotated[AsyncSession, Depends(get_db)]
PageNumber = Annotated[int, Query(ge=1, le=10_000)]
Search = Annotated[str, Query(max_length=100)]
PAGE_SIZE = 20


def matching(query, search: str, *columns):
    text = search.strip()
    if not text:
        return query
    return query.where(or_(*(column.icontains(text, autoescape=True) for column in columns)))


def page_of(query, page: int):
    return query.limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)


@router.get("/analytics")
async def analytics(db: Db, days: Days = "30") -> AnalyticsOut:
    return await reports.analytics(db, int(days))


@router.get("/theatres")
async def theatres(db: Db, search: Search = "", page: PageNumber = 1) -> Page[AdminTheatre]:
    screens = select(func.count(Screen.id)).where(Screen.theatre_id == Theatre.id).scalar_subquery()
    shows = (
        select(func.count(Show.id))
        .join(Screen, Screen.id == Show.screen_id)
        .where(Screen.theatre_id == Theatre.id, *UPCOMING)
        .scalar_subquery()
    )
    sold = (
        select(func.count(BookingSeat.id))
        .join(Screen, Screen.id == BookingSeat.screen_id)
        .where(Screen.theatre_id == Theatre.id, BookingSeat.status == SeatSaleStatus.CONFIRMED)
        .scalar_subquery()
    )
    query = (
        select(Theatre, City.name, VendorProfile.business_name, screens, shows, sold)
        .join(City, City.id == Theatre.city_id)
        .join(VendorProfile, VendorProfile.id == Theatre.vendor_id)
        .order_by(Theatre.name, Theatre.id)
    )
    query = matching(query, search, Theatre.name, City.name, VendorProfile.business_name)
    items = [
        AdminTheatre(
            id=theatre.id, name=theatre.name, city=city, business_name=business,
            vendor_id=theatre.vendor_id, is_active=theatre.is_active, screens=screen_count,
            upcoming_shows=show_count, tickets_sold=sold_count,
        )
        for theatre, city, business, screen_count, show_count, sold_count in await db.execute(
            page_of(query, page)
        )
    ]  # fmt: skip
    total = await reports.count_rows(db, query.with_only_columns(Theatre.id))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get("/movies")
async def list_movies(db: Db, search: Search = "", page: PageNumber = 1) -> Page[AdminMovie]:
    def count(column, *where):
        return select(func.count(column)).where(*where)

    listed = count(TheatreMovie.theatre_id, TheatreMovie.movie_id == Movie.id).scalar_subquery()
    shows = count(Show.id, Show.movie_id == Movie.id, *UPCOMING).scalar_subquery()
    sold = (
        count(
            BookingSeat.id,
            Show.movie_id == Movie.id,
            BookingSeat.status == SeatSaleStatus.CONFIRMED,
        )
        .join(Show, Show.id == BookingSeat.show_id)
        .scalar_subquery()
    )
    reviews = count(MovieReview.id, MovieReview.movie_id == Movie.id).scalar_subquery()
    rating = (
        select(func.avg(MovieReview.rating))
        .where(MovieReview.movie_id == Movie.id)
        .scalar_subquery()
    )
    query = (
        select(Movie, VendorProfile.business_name, listed, shows, sold, reviews, rating)
        .outerjoin(VendorProfile, VendorProfile.id == Movie.created_by_vendor_id)
        .order_by(Movie.title, Movie.id)
    )
    query = matching(query, search, Movie.title)
    items = [
        AdminMovie(
            id=movie.id, title=movie.title, release_date=movie.release_date, added_by=business,
            theatres=in_theatres, upcoming_shows=show_count, tickets_sold=sold_count,
            rating=round(float(average), 1) if average is not None else None,
            reviews=review_count,
        )
        for movie, business, in_theatres, show_count, sold_count, review_count, average
        in await db.execute(page_of(query, page))
    ]  # fmt: skip
    total = await reports.count_rows(db, query.with_only_columns(Movie.id))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get("/movies/{movie_id}")
async def read_movie(movie_id: uuid.UUID, db: Db) -> MovieOut:
    movie = await db.get(Movie, movie_id)
    if movie is None:
        raise missing("Movie")
    return await movies.details(db, movie, mine=True)


@router.patch("/movies/{movie_id}", status_code=204)
async def correct_movie(movie_id: uuid.UUID, body: MovieIn, admin: Admin, db: Db) -> None:
    """Movies are shared between vendors, so an administrator can fix a mistake in any of them."""
    movie = await db.scalar(select(Movie).where(Movie.id == movie_id).with_for_update())
    if movie is None:
        raise missing("Movie")
    await movies.change(db, movie, body)
    record(db, admin, "movie.correct", "movie", movie.id, name=body.title)
    await db.commit()


@router.get("/shows")
async def shows(
    db: Db, search: Search = "", when: ShowsWhen = "upcoming", page: PageNumber = 1
) -> Page[AdminShow]:
    query = (
        select(
            Show, Movie.title, Theatre.name, Screen.name, City.name,
            VendorProfile.business_name, reports.SEAT_COUNT, reports.SOLD_COUNT,
        )
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Screen.theatre_id)
        .join(City, City.id == Theatre.city_id)
        .join(VendorProfile, VendorProfile.id == Theatre.vendor_id)
    )  # fmt: skip
    if when == "past":
        query = query.where(Show.starts_at <= func.now(), NOT_CANCELLED)
        query = query.order_by(Show.starts_at.desc(), Show.id)
    elif when == "cancelled":
        query = query.where(~NOT_CANCELLED).order_by(Show.starts_at.desc(), Show.id)
    else:
        query = query.where(*UPCOMING).order_by(Show.starts_at, Show.id)
    query = matching(query, search, Movie.title, Theatre.name, City.name)
    items = [
        AdminShow(
            id=show.id, movie_title=title, theatre_name=theatre, screen_name=screen, city=city,
            business_name=business, starts_at=show.starts_at, status=show.status,
            seats=seats, sold=sold,
        )
        for show, title, theatre, screen, city, business, seats, sold in await db.execute(
            page_of(query, page)
        )
    ]  # fmt: skip
    total = await reports.count_rows(db, query.with_only_columns(Show.id))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get("/bookings")
async def bookings(
    db: Db, search: Search = "", status: SoldState | None = None, page: PageNumber = 1
) -> Page[AdminBooking]:
    query = reports.sold_bookings()
    if status:
        query = query.where(Booking.status == status)
    query = matching(query, search, Booking.booking_code, User.email, Movie.title, Theatre.name)
    items = await reports.bookings_out(db, page_of(query, page), AdminBooking)
    total = await reports.count_rows(db, query.with_only_columns(Booking.id))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


def record(db: AsyncSession, admin: User, action: str, kind: str, target_id, **details) -> None:
    db.add(
        AuditLog(
            actor_id=admin.id,
            action=action,
            target_type=kind,
            target_id=target_id,
            details=details,
        )
    )


@router.get("/activity")
async def activity(db: Db, page: PageNumber = 1) -> Page[ActivityOut]:
    """Approvals, suspensions, cancelled shows and other decisions, newest first."""
    query = (
        select(AuditLog, User.full_name, User.email)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
    )
    rows = (await db.execute(page_of(query, page))).all()

    async def names(kind: str, statement) -> dict:
        ids = [log.target_id for log, *_ in rows if log.target_type == kind]
        return {key: name for key, name in await db.execute(statement(ids))} if ids else {}

    targets = {
        **await names("user", lambda ids: select(User.id, User.email).where(User.id.in_(ids))),
        **await names(
            "vendor",
            lambda ids: select(VendorProfile.id, VendorProfile.business_name).where(
                VendorProfile.id.in_(ids)
            ),
        ),
        **await names(
            "show",
            lambda ids: (
                select(Show.id, Movie.title)
                .join(Movie, Movie.id == Show.movie_id)
                .where(Show.id.in_(ids))
            ),
        ),
        **await names("movie", lambda ids: select(Movie.id, Movie.title).where(Movie.id.in_(ids))),
        **await names(
            "issue",
            lambda ids: select(IssueReport.id, IssueReport.subject).where(IssueReport.id.in_(ids)),
        ),
    }
    items = [
        ActivityOut(
            id=log.id, action=log.action, by=name or email or "Deleted account",
            target=targets.get(log.target_id, "Deleted"), reason=log.details.get("reason"),
            at=log.created_at,
        )
        for log, name, email in rows
    ]  # fmt: skip
    total = await reports.count_rows(db, select(AuditLog.id))
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


def issues_query():
    return (
        select(IssueReport, User, UserRole.role)
        .join(User, User.id == IssueReport.reporter_id)
        .join(UserRole, UserRole.user_id == User.id)
    )


def issue_out(issue: IssueReport, user: User, role: str) -> AdminIssue:
    return AdminIssue(
        id=issue.id, subject=issue.subject, description=issue.description, status=issue.status,
        admin_note=issue.admin_note, created_at=issue.created_at, updated_at=issue.updated_at,
        reporter_name=user.full_name or "No name", reporter_email=user.email, reporter_role=role,
    )  # fmt: skip


@router.get("/issues")
async def issues(
    db: Db, search: Search = "", status: IssueState | None = None, page: PageNumber = 1
) -> Page[AdminIssue]:
    """Oldest first, so nobody waits longer than they should."""
    query = issues_query()
    if status:
        query = query.where(IssueReport.status == status)
    query = matching(query, search, IssueReport.subject, User.email)
    order = (IssueReport.status == "RESOLVED", IssueReport.created_at, IssueReport.id)
    rows = await db.execute(page_of(query.order_by(*order), page))
    total = await reports.count_rows(db, query.with_only_columns(IssueReport.id))
    items = [issue_out(*row) for row in rows]
    return Page(items=items, total=total, page=page, page_size=PAGE_SIZE)


@router.get("/issues/{issue_id}")
async def read_issue(issue_id: uuid.UUID, db: Db) -> AdminIssue:
    row = (await db.execute(issues_query().where(IssueReport.id == issue_id))).first()
    if row is None:
        raise missing("Report")
    return issue_out(*row)


@router.patch("/issues/{issue_id}", status_code=204)
async def update_issue(issue_id: uuid.UUID, body: IssueUpdate, admin: Admin, db: Db) -> None:
    issue = await db.scalar(select(IssueReport).where(IssueReport.id == issue_id).with_for_update())
    if issue is None:
        raise missing("Report")
    if issue.status != body.status:
        record(db, admin, f"issue.{body.status.lower()}", "issue", issue.id)
    issue.status = body.status
    issue.admin_note = body.admin_note or None
    await db.commit()
