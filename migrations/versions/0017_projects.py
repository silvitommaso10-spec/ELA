"""The projects ELA works on, and what happened to each: ``projects`` and ``project_events`` (M14.7,
ADR 0084 §1).

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-26

Two new tables; ``questions`` trades the index on its session for one on its project, which is what
the work on a project reads by. A project is a row that never changes, and what happens to it is a
row more: no column is a state. ``fact`` is one JSON document, whose ``kind`` says which fact it is.

Reversible: it does not touch ``audit_events``. The downgrade drops the two tables, and with them
the projects; the ``PROJECT_CHANGED`` of the audit keep that there were, and never a word of them.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("phrase", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "project_events",
        sa.Column("seq", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("fact", sa.JSON(), nullable=False),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_project_events_project_id", "project_events", ["project_id"])
    op.drop_index("ix_questions_session_id", table_name="questions")
    op.create_index("ix_questions_project_id", "questions", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_questions_project_id", table_name="questions")
    op.create_index("ix_questions_session_id", "questions", ["session_id"])
    op.drop_index("ix_project_events_project_id", table_name="project_events")
    op.drop_table("project_events")
    op.drop_table("projects")
