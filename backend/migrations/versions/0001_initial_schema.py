"""initial schema

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


TABLES = [
    "alembic_version", "audit_log", "booking_seats", "bookings", "cities", "issue_reports",
    "movie_credits", "movie_reviews", "movies", "payments", "screens", "seats", "show_prices",
    "shows", "theatre_movies", "theatre_reviews", "theatres", "user_preferences", "user_roles",
    "users", "vendor_documents", "vendor_profiles",
]  # fmt: skip


def lock_down_direct_access() -> None:
    """Supabase can expose tables straight to browsers. CineVerse never uses that, so row
    level security is on with no policies, and the browser roles lose every permission.
    Only the backend, which connects as the table owner, can read or write."""
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        for role in ("anon", "authenticated"):
            op.execute(
                f"""DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    REVOKE ALL ON TABLE {table} FROM {role};
                END IF; END $$"""
            )


def upgrade() -> None:
    # Needed by the rule that stops two shows overlapping on one screen.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "cities",
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("state", sa.String(length=80), nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cities")),
        sa.UniqueConstraint("name", name=op.f("uq_cities_name")),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=120), server_default="", nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("city_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["city_id"], ["cities.id"], name=op.f("fk_users_city_id"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=False)
    op.create_table(
        "audit_log",
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column(
            "details", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_audit_log_actor_id"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_log")),
    )
    op.create_index(op.f("ix_audit_log_actor_id"), "audit_log", ["actor_id"], unique=False)
    op.create_index(op.f("ix_audit_log_created_at"), "audit_log", ["created_at"], unique=False)
    op.create_table(
        "issue_reports",
        sa.Column("reporter_id", sa.Uuid(), nullable=False),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="OPEN", nullable=False),
        sa.Column("admin_note", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED')",
            name=op.f("ck_issue_reports_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"],
            ["users.id"],
            name=op.f("fk_issue_reports_reporter_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_issue_reports")),
    )
    op.create_index(
        op.f("ix_issue_reports_reporter_id"), "issue_reports", ["reporter_id"], unique=False
    )
    op.create_index(
        op.f("ix_issue_reports_status_created_at"),
        "issue_reports",
        ["status", "created_at"],
        unique=False,
    )
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "genres", postgresql.ARRAY(sa.String(length=40)), server_default="{}", nullable=False
        ),
        sa.Column(
            "languages", postgresql.ARRAY(sa.String(length=40)), server_default="{}", nullable=False
        ),
        sa.Column(
            "formats", postgresql.ARRAY(sa.String(length=20)), server_default="{}", nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_preferences_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_preferences")),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=20), server_default="USER", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('USER', 'VENDOR', 'ADMIN')", name=op.f("ck_user_roles_role_valid")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_roles_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_roles")),
    )
    op.create_table(
        "vendor_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("business_name", sa.String(length=160), nullable=False),
        sa.Column("business_address", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="PENDING", nullable=False),
        sa.Column("status_reason", sa.String(length=500), nullable=True),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED')",
            name=op.f("ck_vendor_profiles_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_vendor_profiles_reviewed_by"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_vendor_profiles_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vendor_profiles")),
        sa.UniqueConstraint("user_id", name=op.f("uq_vendor_profiles_user_id")),
    )
    op.create_index(
        op.f("ix_vendor_profiles_status_submitted_at"),
        "vendor_profiles",
        ["status", "submitted_at"],
        unique=False,
    )
    op.create_table(
        "movies",
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("duration_min", sa.Integer(), nullable=False),
        sa.Column("release_date", sa.Date(), nullable=False),
        sa.Column("age_rating", sa.String(length=10), nullable=False),
        sa.Column("genres", postgresql.ARRAY(sa.String(length=40)), nullable=False),
        sa.Column("languages", postgresql.ARRAY(sa.String(length=40)), nullable=False),
        sa.Column("formats", postgresql.ARRAY(sa.String(length=20)), nullable=False),
        sa.Column("poster_path", sa.String(length=400), nullable=True),
        sa.Column("trailer_url", sa.String(length=400), nullable=True),
        sa.Column("created_by_vendor_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "age_rating IN ('U', 'UA 7+', 'UA 13+', 'UA 16+', 'A')",
            name=op.f("ck_movies_age_valid"),
        ),
        sa.CheckConstraint("duration_min BETWEEN 1 AND 600", name=op.f("ck_movies_duration_valid")),
        sa.ForeignKeyConstraint(
            ["created_by_vendor_id"],
            ["vendor_profiles.id"],
            name=op.f("fk_movies_created_by_vendor_id"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movies")),
    )
    op.create_index(
        op.f("ix_movies_created_by_vendor_id"), "movies", ["created_by_vendor_id"], unique=False
    )
    op.create_index("ix_movies_genres", "movies", ["genres"], unique=False, postgresql_using="gin")
    op.create_index(
        "ix_movies_languages", "movies", ["languages"], unique=False, postgresql_using="gin"
    )
    op.create_index(op.f("ix_movies_release_date"), "movies", ["release_date"], unique=False)
    op.create_index(op.f("ix_movies_title"), "movies", ["title"], unique=False)
    op.create_table(
        "theatres",
        sa.Column("vendor_id", sa.Uuid(), nullable=False),
        sa.Column("city_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column(
            "facilities",
            postgresql.ARRAY(sa.String(length=60)),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name=op.f("ck_theatres_latitude_valid")),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180", name=op.f("ck_theatres_longitude_valid")
        ),
        sa.ForeignKeyConstraint(
            ["city_id"], ["cities.id"], name=op.f("fk_theatres_city_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["vendor_id"],
            ["vendor_profiles.id"],
            name=op.f("fk_theatres_vendor_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_theatres")),
    )
    op.create_index(op.f("ix_theatres_city_id"), "theatres", ["city_id"], unique=False)
    op.create_index(op.f("ix_theatres_vendor_id"), "theatres", ["vendor_id"], unique=False)
    op.create_table(
        "vendor_documents",
        sa.Column("vendor_id", sa.Uuid(), nullable=False),
        sa.Column("file_name", sa.String(length=200), nullable=False),
        sa.Column("content_type", sa.String(length=60), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(length=400), nullable=False),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["vendor_id"],
            ["vendor_profiles.id"],
            name=op.f("fk_vendor_documents_vendor_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vendor_documents")),
        sa.UniqueConstraint("storage_path", name=op.f("uq_vendor_documents_storage_path")),
    )
    op.create_index(
        op.f("ix_vendor_documents_vendor_id"), "vendor_documents", ["vendor_id"], unique=False
    )
    op.create_table(
        "movie_credits",
        sa.Column("movie_id", sa.Uuid(), nullable=False),
        sa.Column("person_name", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("credited_as", sa.String(length=120), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint("kind IN ('CAST', 'CREW')", name=op.f("ck_movie_credits_kind_valid")),
        sa.ForeignKeyConstraint(
            ["movie_id"], ["movies.id"], name=op.f("fk_movie_credits_movie_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movie_credits")),
    )
    op.create_index(op.f("ix_movie_credits_movie_id"), "movie_credits", ["movie_id"], unique=False)
    op.create_table(
        "movie_reviews",
        sa.Column("movie_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.String(length=1000), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name=op.f("ck_movie_reviews_rating_valid")),
        sa.ForeignKeyConstraint(
            ["movie_id"], ["movies.id"], name=op.f("fk_movie_reviews_movie_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_movie_reviews_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movie_reviews")),
        sa.UniqueConstraint("movie_id", "user_id", name=op.f("uq_movie_reviews_movie_id_user_id")),
    )
    op.create_index(op.f("ix_movie_reviews_user_id"), "movie_reviews", ["user_id"], unique=False)
    op.create_table(
        "screens",
        sa.Column("theatre_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("screen_type", sa.String(length=40), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("column_count", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("column_count BETWEEN 1 AND 60", name=op.f("ck_screens_columns_valid")),
        sa.CheckConstraint("row_count BETWEEN 1 AND 40", name=op.f("ck_screens_rows_valid")),
        sa.ForeignKeyConstraint(
            ["theatre_id"], ["theatres.id"], name=op.f("fk_screens_theatre_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_screens")),
        sa.UniqueConstraint("theatre_id", "name", name=op.f("uq_screens_theatre_id_name")),
    )
    op.create_table(
        "theatre_movies",
        sa.Column("theatre_id", sa.Uuid(), nullable=False),
        sa.Column("movie_id", sa.Uuid(), nullable=False),
        sa.Column(
            "added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["movie_id"], ["movies.id"], name=op.f("fk_theatre_movies_movie_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["theatre_id"],
            ["theatres.id"],
            name=op.f("fk_theatre_movies_theatre_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("theatre_id", "movie_id", name=op.f("pk_theatre_movies")),
    )
    op.create_index(
        op.f("ix_theatre_movies_movie_id"), "theatre_movies", ["movie_id"], unique=False
    )
    op.create_table(
        "theatre_reviews",
        sa.Column("theatre_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.String(length=1000), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name=op.f("ck_theatre_reviews_rating_valid")),
        sa.ForeignKeyConstraint(
            ["theatre_id"],
            ["theatres.id"],
            name=op.f("fk_theatre_reviews_theatre_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_theatre_reviews_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_theatre_reviews")),
        sa.UniqueConstraint(
            "theatre_id", "user_id", name=op.f("uq_theatre_reviews_theatre_id_user_id")
        ),
    )
    op.create_index(
        op.f("ix_theatre_reviews_user_id"), "theatre_reviews", ["user_id"], unique=False
    )
    op.create_table(
        "seats",
        sa.Column("screen_id", sa.Uuid(), nullable=False),
        sa.Column("row_label", sa.String(length=4), nullable=False),
        sa.Column("seat_number", sa.Integer(), nullable=False),
        sa.Column("grid_row", sa.Integer(), nullable=False),
        sa.Column("grid_col", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint(
            "category IN ('SILVER', 'GOLD', 'PLATINUM', 'RECLINER')",
            name=op.f("ck_seats_category_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["screen_id"], ["screens.id"], name=op.f("fk_seats_screen_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seats")),
        sa.UniqueConstraint("id", "screen_id", name=op.f("uq_seats_id_screen_id")),
        sa.UniqueConstraint(
            "screen_id", "grid_row", "grid_col", name=op.f("uq_seats_screen_id_grid_row_grid_col")
        ),
        sa.UniqueConstraint(
            "screen_id",
            "row_label",
            "seat_number",
            name=op.f("uq_seats_screen_id_row_label_seat_number"),
        ),
    )
    op.create_table(
        "shows",
        sa.Column("movie_id", sa.Uuid(), nullable=False),
        sa.Column("screen_id", sa.Uuid(), nullable=False),
        sa.Column("language", sa.String(length=40), nullable=False),
        sa.Column("format", sa.String(length=20), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="SCHEDULED", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        postgresql.ExcludeConstraint(
            (sa.column("screen_id"), "="),
            (sa.text("tstzrange(starts_at, ends_at)"), "&&"),
            where=sa.text("status <> 'CANCELLED'"),
            using="gist",
            name="ex_shows_no_screen_overlap",
        ),
        sa.CheckConstraint(
            "status IN ('SCHEDULED', 'CLOSED', 'CANCELLED')", name=op.f("ck_shows_status_valid")
        ),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_shows_times_valid")),
        sa.ForeignKeyConstraint(
            ["movie_id"], ["movies.id"], name=op.f("fk_shows_movie_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["screen_id"], ["screens.id"], name=op.f("fk_shows_screen_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shows")),
        sa.UniqueConstraint("id", "screen_id", name=op.f("uq_shows_id_screen_id")),
    )
    op.create_index(
        op.f("ix_shows_movie_id_starts_at"), "shows", ["movie_id", "starts_at"], unique=False
    )
    op.create_index(
        op.f("ix_shows_screen_id_starts_at"), "shows", ["screen_id", "starts_at"], unique=False
    )
    op.create_table(
        "bookings",
        sa.Column("booking_code", sa.String(length=16), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("show_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="PENDING", nullable=False),
        sa.Column("ticket_paise", sa.Integer(), nullable=False),
        sa.Column("fee_paise", sa.Integer(), nullable=False),
        sa.Column("tax_paise", sa.Integer(), nullable=False),
        sa.Column("total_paise", sa.Integer(), nullable=False),
        sa.Column("ticket_token", sa.String(length=64), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'EXPIRED', 'CANCELLED')",
            name=op.f("ck_bookings_status_valid"),
        ),
        sa.CheckConstraint(
            "ticket_paise >= 0 AND fee_paise >= 0 AND tax_paise >= 0",
            name=op.f("ck_bookings_amounts"),
        ),
        sa.CheckConstraint(
            "total_paise = ticket_paise + fee_paise + tax_paise", name=op.f("ck_bookings_total")
        ),
        sa.ForeignKeyConstraint(
            ["show_id"], ["shows.id"], name=op.f("fk_bookings_show_id"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_bookings_user_id"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bookings")),
        sa.UniqueConstraint("booking_code", name=op.f("uq_bookings_booking_code")),
        sa.UniqueConstraint("id", "show_id", name=op.f("uq_bookings_id_show_id")),
        sa.UniqueConstraint("ticket_token", name=op.f("uq_bookings_ticket_token")),
    )
    op.create_index(op.f("ix_bookings_show_id"), "bookings", ["show_id"], unique=False)
    op.create_index(
        op.f("ix_bookings_user_id_created_at"), "bookings", ["user_id", "created_at"], unique=False
    )
    op.create_table(
        "show_prices",
        sa.Column("show_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("price_paise", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "category IN ('SILVER', 'GOLD', 'PLATINUM', 'RECLINER')",
            name=op.f("ck_show_prices_category_valid"),
        ),
        sa.CheckConstraint("price_paise >= 0", name=op.f("ck_show_prices_price_valid")),
        sa.ForeignKeyConstraint(
            ["show_id"], ["shows.id"], name=op.f("fk_show_prices_show_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("show_id", "category", name=op.f("pk_show_prices")),
    )
    op.create_table(
        "booking_seats",
        sa.Column("booking_id", sa.Uuid(), nullable=False),
        sa.Column("show_id", sa.Uuid(), nullable=False),
        sa.Column("screen_id", sa.Uuid(), nullable=False),
        sa.Column("seat_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("price_paise", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="CONFIRMED", nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint(
            "category IN ('SILVER', 'GOLD', 'PLATINUM', 'RECLINER')",
            name=op.f("ck_booking_seats_category_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('CONFIRMED', 'CANCELLED')", name=op.f("ck_booking_seats_status_valid")
        ),
        sa.CheckConstraint("price_paise >= 0", name=op.f("ck_booking_seats_price_valid")),
        sa.ForeignKeyConstraint(
            ["booking_id", "show_id"],
            ["bookings.id", "bookings.show_id"],
            name=op.f("fk_booking_seats_booking_id_show_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["seat_id", "screen_id"],
            ["seats.id", "seats.screen_id"],
            name=op.f("fk_booking_seats_seat_id_screen_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["show_id", "screen_id"],
            ["shows.id", "shows.screen_id"],
            name=op.f("fk_booking_seats_show_id_screen_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_booking_seats")),
    )
    op.create_index(
        op.f("ix_booking_seats_booking_id"), "booking_seats", ["booking_id"], unique=False
    )
    op.create_index(op.f("ix_booking_seats_seat_id"), "booking_seats", ["seat_id"], unique=False)
    op.create_index(
        "uq_active_show_seat",
        "booking_seats",
        ["show_id", "seat_id"],
        unique=True,
        postgresql_where=sa.text("status = 'CONFIRMED'"),
    )
    op.create_table(
        "payments",
        sa.Column("booking_id", sa.Uuid(), nullable=False),
        sa.Column("request_key", sa.String(length=80), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('SUCCEEDED', 'FAILED', 'REFUNDED')", name=op.f("ck_payments_status_valid")
        ),
        sa.CheckConstraint("amount_paise >= 0", name=op.f("ck_payments_amount_valid")),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name=op.f("fk_payments_booking_id"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payments")),
        sa.UniqueConstraint("request_key", name=op.f("uq_payments_request_key")),
    )
    op.create_index(op.f("ix_payments_booking_id"), "payments", ["booking_id"], unique=False)

    lock_down_direct_access()


def downgrade() -> None:
    op.drop_index(op.f("ix_payments_booking_id"), table_name="payments")
    op.drop_table("payments")
    op.drop_index(
        "uq_active_show_seat",
        table_name="booking_seats",
        postgresql_where=sa.text("status = 'CONFIRMED'"),
    )
    op.drop_index(op.f("ix_booking_seats_seat_id"), table_name="booking_seats")
    op.drop_index(op.f("ix_booking_seats_booking_id"), table_name="booking_seats")
    op.drop_table("booking_seats")
    op.drop_table("show_prices")
    op.drop_index(op.f("ix_bookings_user_id_created_at"), table_name="bookings")
    op.drop_index(op.f("ix_bookings_show_id"), table_name="bookings")
    op.drop_table("bookings")
    op.drop_index(op.f("ix_shows_screen_id_starts_at"), table_name="shows")
    op.drop_index(op.f("ix_shows_movie_id_starts_at"), table_name="shows")
    op.drop_table("shows")
    op.drop_table("seats")
    op.drop_index(op.f("ix_theatre_reviews_user_id"), table_name="theatre_reviews")
    op.drop_table("theatre_reviews")
    op.drop_index(op.f("ix_theatre_movies_movie_id"), table_name="theatre_movies")
    op.drop_table("theatre_movies")
    op.drop_table("screens")
    op.drop_index(op.f("ix_movie_reviews_user_id"), table_name="movie_reviews")
    op.drop_table("movie_reviews")
    op.drop_index(op.f("ix_movie_credits_movie_id"), table_name="movie_credits")
    op.drop_table("movie_credits")
    op.drop_index(op.f("ix_vendor_documents_vendor_id"), table_name="vendor_documents")
    op.drop_table("vendor_documents")
    op.drop_index(op.f("ix_theatres_vendor_id"), table_name="theatres")
    op.drop_index(op.f("ix_theatres_city_id"), table_name="theatres")
    op.drop_table("theatres")
    op.drop_index(op.f("ix_movies_title"), table_name="movies")
    op.drop_index(op.f("ix_movies_release_date"), table_name="movies")
    op.drop_index("ix_movies_languages", table_name="movies", postgresql_using="gin")
    op.drop_index("ix_movies_genres", table_name="movies", postgresql_using="gin")
    op.drop_index(op.f("ix_movies_created_by_vendor_id"), table_name="movies")
    op.drop_table("movies")
    op.drop_index(op.f("ix_vendor_profiles_status_submitted_at"), table_name="vendor_profiles")
    op.drop_table("vendor_profiles")
    op.drop_table("user_roles")
    op.drop_table("user_preferences")
    op.drop_index(op.f("ix_issue_reports_status_created_at"), table_name="issue_reports")
    op.drop_index(op.f("ix_issue_reports_reporter_id"), table_name="issue_reports")
    op.drop_table("issue_reports")
    op.drop_index(op.f("ix_audit_log_created_at"), table_name="audit_log")
    op.drop_index(op.f("ix_audit_log_actor_id"), table_name="audit_log")
    op.drop_table("audit_log")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
    op.drop_table("cities")
