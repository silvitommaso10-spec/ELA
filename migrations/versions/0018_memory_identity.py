"""Whose the memory is: ``memory_identity`` (M15.4, ADR 0087 §1).

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-28

One new table of one row at most: the id that is also in the folder of the memory, and whether that
folder was ever made. **No word of a memory is in the database**, here or in another table.

Reversible: it does not touch ``audit_events``. The downgrade drops the table and leaves the folder
where it is: an ELA without the row takes it for another's, and does not open it.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "memory_identity",
        sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("memory_id", sa.String(), nullable=False, unique=True),
        sa.Column("folder_made", sa.Boolean(), nullable=False),
        sqlite_autoincrement=True,
    )


def downgrade() -> None:
    op.drop_table("memory_identity")
