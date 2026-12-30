import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimesMixin, one_of, status_column
from app.models.enums import SeatCategory, ShowStatus


class City(IdMixin, Base):
    __tablename__ = "cities"

    name: Mapped[str] = mapped_column(String(80), unique=True)
    state: Mapped[str] = mapped_column(String(80))
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))


class Movie(IdMixin, TimesMixin, Base):
    __tablename__ = "movies"
    __table_args__ = (
        CheckConstraint("duration_min BETWEEN 1 AND 600", name="duration_valid"),
        CheckConstraint("age_rating IN ('U', 'UA 7+', 'UA 13+', 'UA 16+', 'A')", name="age_valid"),
        Index("ix_movies_genres", "genres", postgresql_using="gin"),
        Index("ix_movies_languages", "languages", postgresql_using="gin"),
    )

    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text)
    duration_min: Mapped[int]
    release_date: Mapped[date] = mapped_column(index=True)
    age_rating: Mapped[str] = mapped_column(String(10))
    genres: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    languages: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    formats: Mapped[list[str]] = mapped_column(ARRAY(String(20)))
    poster_path: Mapped[str | None] = mapped_column(String(400))
    trailer_url: Mapped[str | None] = mapped_column(String(400))
    created_by_vendor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vendor_profiles.id", ondelete="SET NULL"), index=True
    )


class MovieCredit(IdMixin, Base):
    __tablename__ = "movie_credits"
    __table_args__ = (CheckConstraint("kind IN ('CAST', 'CREW')", name="kind_valid"),)

    movie_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("movies.id", ondelete="CASCADE"), index=True
    )
    person_name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(10))
    credited_as: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(server_default="0")


class MovieReview(IdMixin, TimesMixin, Base):
    __tablename__ = "movie_reviews"
    __table_args__ = (
        UniqueConstraint("movie_id", "user_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_valid"),
    )

    movie_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movies.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    rating: Mapped[int]
    comment: Mapped[str | None] = mapped_column(String(1000))


class Theatre(IdMixin, TimesMixin, Base):
    __tablename__ = "theatres"
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_valid"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_valid"),
    )

    vendor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"), index=True
    )
    city_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cities.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    address: Mapped[str] = mapped_column(String(500))
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    facilities: Mapped[list[str]] = mapped_column(ARRAY(String(60)), server_default="{}")
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class TheatreMovie(Base):
    __tablename__ = "theatre_movies"

    theatre_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("theatres.id", ondelete="CASCADE"), primary_key=True
    )
    movie_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("movies.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TheatreReview(IdMixin, TimesMixin, Base):
    __tablename__ = "theatre_reviews"
    __table_args__ = (
        UniqueConstraint("theatre_id", "user_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_valid"),
    )

    theatre_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("theatres.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    rating: Mapped[int]
    comment: Mapped[str | None] = mapped_column(String(1000))


class Screen(IdMixin, TimesMixin, Base):
    __tablename__ = "screens"
    __table_args__ = (
        UniqueConstraint("theatre_id", "name"),
        CheckConstraint("row_count BETWEEN 1 AND 40", name="rows_valid"),
        CheckConstraint("column_count BETWEEN 1 AND 60", name="columns_valid"),
    )

    theatre_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("theatres.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(60))
    screen_type: Mapped[str] = mapped_column(String(40))
    row_count: Mapped[int]
    column_count: Mapped[int]


class Seat(IdMixin, Base):
    __tablename__ = "seats"
    __table_args__ = (
        one_of("category", SeatCategory),
        UniqueConstraint("screen_id", "row_label", "seat_number"),
        UniqueConstraint("screen_id", "grid_row", "grid_col"),
        # Lets booking_seats prove a seat belongs to the show's screen.
        UniqueConstraint("id", "screen_id"),
    )

    screen_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("screens.id", ondelete="CASCADE"))
    row_label: Mapped[str] = mapped_column(String(4))
    seat_number: Mapped[int]
    grid_row: Mapped[int]
    grid_col: Mapped[int]
    category: Mapped[str] = status_column()


class Show(IdMixin, TimesMixin, Base):
    __tablename__ = "shows"
    __table_args__ = (
        one_of("status", ShowStatus),
        CheckConstraint("ends_at > starts_at", name="times_valid"),
        UniqueConstraint("id", "screen_id"),
        # Two active shows cannot overlap on one screen.
        ExcludeConstraint(
            ("screen_id", "="),
            (text("tstzrange(starts_at, ends_at)"), "&&"),
            where=text("status <> 'CANCELLED'"),
            using="gist",
            name="ex_shows_no_screen_overlap",
        ),
        Index(None, "movie_id", "starts_at"),
        Index(None, "screen_id", "starts_at"),
    )

    movie_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("movies.id", ondelete="RESTRICT"))
    screen_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("screens.id", ondelete="RESTRICT"))
    language: Mapped[str] = mapped_column(String(40))
    format: Mapped[str] = mapped_column(String(20))
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    status: Mapped[str] = status_column(ShowStatus.SCHEDULED)


class ShowPrice(Base):
    __tablename__ = "show_prices"
    __table_args__ = (
        one_of("category", SeatCategory),
        CheckConstraint("price_paise >= 0", name="price_valid"),
    )

    show_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shows.id", ondelete="CASCADE"), primary_key=True
    )
    category: Mapped[str] = mapped_column(String(20), primary_key=True)
    price_paise: Mapped[int]
