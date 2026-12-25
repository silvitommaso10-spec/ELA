"""The questions of the sessions that work on a project: ``questions`` (M14.7, ADR 0083 §9).

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-25

One new table and nothing else changes. A question is born without an answer, is answered once,
and never expires: the three columns of the answer are nullable and written together, by one
conditional ``UPDATE``. ``heard_at`` is when the session heard the answer: until then a start-up of
ELA sends it again.

Reversible: it does not touch ``audit_events``. The downgrade drops the table, and with it the
questions and the answers; the ``QUESTION_ASKED`` and ``QUESTION_ANSWERED`` of the audit keep that
there were, and never a word of either.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "questions",
        sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.String(255), nullable=False),
        sa.Column("model", sa.String(255), nullable=False),
        sa.Column("cause", sa.String(32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("choices", sa.JSON(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("answered_at", sa.DateTime(), nullable=True),
        sa.Column("answered_by", sa.String(255), nullable=True),
        sa.Column("heard_at", sa.DateTime(), nullable=True),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_questions_session_id", "questions", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_questions_session_id", table_name="questions")
    op.drop_table("questions")
