
#This file stores the many-to-many relationship between users and roles.

from sqlalchemy import Table, Column, ForeignKey

from app.core.database import Base


# Connects users with their assigned roles.
# A user can have multiple roles.
# A role can belong to multiple users.

user_roles = Table(
    "user_roles",
    Base.metadata,

    Column(
        "user_id",
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),

    Column(
        "role_id",
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


