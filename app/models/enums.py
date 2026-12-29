"""Allowed values for fixed-choice columns.

The database stores these values as short strings. Each table also has a
CHECK constraint, so PostgreSQL rejects any value that is not in this list.
"""
import enum


class UserRole(str, enum.Enum):
    TOURIST = "tourist"
    PROVIDER = "provider"
    ADMIN = "admin"


class ServiceGroup(str, enum.Enum):
    ACCOMMODATION = "accommodation"
    TRANSPORT = "transport"
    TOURISM = "tourism"


class ApprovalStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ListingStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class EnquiryStatus(str, enum.Enum):
    PENDING = "pending"
    RESPONDED = "responded"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CLOSED = "closed"


class ModerationStatus(str, enum.Enum):
    PUBLISHED = "published"
    HIDDEN = "hidden"
