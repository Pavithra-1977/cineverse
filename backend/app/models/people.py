import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, IdMixin, TimesMixin, one_of, status_column
from app.models.enums import IssueStatus, Role, VendorStatus


class User(TimesMixin, Base):
    """A person. The id is the same as their Supabase login id."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), index=True)
    full_name: Mapped[str] = mapped_column(String(120), server_default="")
    phone: Mapped[str | None] = mapped_column(String(20))
    city_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))

    role_row: Mapped["UserRole"] = relationship(back_populates="user")
    vendor_profile: Mapped["VendorProfile | None"] = relationship(
        back_populates="user", foreign_keys="VendorProfile.user_id"
    )

    @property
    def role(self) -> str:
        return self.role_row.role


class UserRole(Base):
    """Kept apart from users so profile edits can never touch a role."""

    __tablename__ = "user_roles"
    __table_args__ = (one_of("role", Role),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = status_column(Role.USER)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="role_row")


class VendorProfile(IdMixin, TimesMixin, Base):
    __tablename__ = "vendor_profiles"
    __table_args__ = (one_of("status", VendorStatus), Index(None, "status", "submitted_at"))

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    business_name: Mapped[str] = mapped_column(String(160))
    business_address: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = status_column(VendorStatus.PENDING)
    status_reason: Mapped[str | None] = mapped_column(String(500))
    submitted_at: Mapped[datetime] = mapped_column(server_default=func.now())
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None]

    user: Mapped[User] = relationship(back_populates="vendor_profile", foreign_keys=[user_id])
    documents: Mapped[list["VendorDocument"]] = relationship(
        back_populates="vendor", order_by="VendorDocument.uploaded_at"
    )


class VendorDocument(IdMixin, Base):
    """The file itself is in private storage. This row only says where."""

    __tablename__ = "vendor_documents"

    vendor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(60))
    size_bytes: Mapped[int]
    storage_path: Mapped[str] = mapped_column(String(400), unique=True)
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())

    vendor: Mapped[VendorProfile] = relationship(back_populates="documents")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    genres: Mapped[list[str]] = mapped_column(ARRAY(String(40)), server_default="{}")
    languages: Mapped[list[str]] = mapped_column(ARRAY(String(40)), server_default="{}")
    formats: Mapped[list[str]] = mapped_column(ARRAY(String(20)), server_default="{}")
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class IssueReport(IdMixin, TimesMixin, Base):
    __tablename__ = "issue_reports"
    __table_args__ = (one_of("status", IssueStatus), Index(None, "status", "created_at"))

    reporter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    subject: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = status_column(IssueStatus.OPEN)
    admin_note: Mapped[str | None] = mapped_column(Text)


class AuditLog(IdMixin, Base):
    """Who did what to whom, and when. Rows are only ever added."""

    __tablename__ = "audit_log"

    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(60))
    target_type: Mapped[str] = mapped_column(String(40))
    target_id: Mapped[uuid.UUID]
    details: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
