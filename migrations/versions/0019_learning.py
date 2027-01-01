"""What ELA learns by itself: ``tasks.errand`` and ``memory_yes`` (M15.4, ADR 0088 §1, §7).

Revision ID: 0019
Revises: 0018
Create Date: 2027-01-01

One column, nullable: the capability ELA gave itself the task for. ``NULL`` is what a task a person
asked for has, and **every task of before this migration is one of those**: until now ELA gave
itself none without a parent, so nothing has to be worked out.

It is a column and not a reading of the id because who lists the tasks asks the database for «the
first N», and there the id of an errand cannot be told from another.

And a table that is only added to: every yes to the page that says what leaves this machine when ELA
learns, and every time it was taken back. Of the page it has the print, not the words.

Reversible: it does not touch ``audit_events``. The downgrade drops the column, and the errands that
are there show among the tasks of the person; and it drops the table, so whoever goes back up is
asked again.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("errand", sa.String(), nullable=True))
    op.create_table(
        "memory_yes",
        sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("given", sa.Boolean(), nullable=False),
        sa.Column("text", sa.String(), nullable=False),
        sa.Column("by", sa.String(), nullable=False),
        sqlite_autoincrement=True,
    )


def downgrade() -> None:
    op.drop_table("memory_yes")
    op.drop_column("tasks", "errand")
