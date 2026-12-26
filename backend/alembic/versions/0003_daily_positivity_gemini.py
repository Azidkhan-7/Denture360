"""Add Daily Positivity Gemini tables (additive only; reuses mood_logs).

Leaves all existing production tables and rows completely untouched.

Revision ID: 0003_daily_positivity_gemini
Revises: 0002_video_learning_hub
Create Date: 2026-12-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_daily_positivity_gemini"
down_revision: Union[str, None] = "0002_video_learning_hub"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "positivity_generated_items" not in existing_tables:
        op.create_table(
            "positivity_generated_items",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("content_type", sa.String(length=32), nullable=False),
            sa.Column("language", sa.String(length=8), nullable=False, server_default="en"),
            sa.Column("mood_context", sa.String(length=32), nullable=True),
            sa.Column("preference_context", sa.String(length=48), nullable=True),
            sa.Column("content_text", sa.Text(), nullable=False),
            sa.Column("challenge_title", sa.String(length=140), nullable=True),
            sa.Column("challenge_category", sa.String(length=48), nullable=True),
            sa.Column("source", sa.String(length=24), nullable=False, server_default="fallback"),
            sa.Column("model_name", sa.String(length=64), nullable=True),
            sa.Column("safety_notice", sa.String(length=240), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "content_type IN ('thought','challenge','gratitude_prompt','affirmation')",
                name="ck_pos_gen_content_type",
            ),
            sa.CheckConstraint("language IN ('en','hi','mr')", name="ck_pos_gen_lang"),
            sa.CheckConstraint("source IN ('gemini','fallback')", name="ck_pos_gen_source"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_positivity_generated_items_user_id", "positivity_generated_items", ["user_id"])
        op.create_index("ix_positivity_generated_items_content_type", "positivity_generated_items", ["content_type"])
        op.create_index("ix_positivity_generated_items_created_at", "positivity_generated_items", ["created_at"])
        op.create_index(
            "ix_pos_gen_user_type_lang_created",
            "positivity_generated_items",
            ["user_id", "content_type", "language", "created_at"],
        )

    if "positivity_saved_thoughts" not in existing_tables:
        op.create_table(
            "positivity_saved_thoughts",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("generated_item_id", sa.String(length=36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["generated_item_id"], ["positivity_generated_items.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("user_id", "generated_item_id", name="uq_pos_saved_user_item"),
        )
        op.create_index("ix_positivity_saved_thoughts_user_id", "positivity_saved_thoughts", ["user_id"])
        op.create_index(
            "ix_positivity_saved_thoughts_generated_item_id",
            "positivity_saved_thoughts",
            ["generated_item_id"],
        )
        op.create_index("ix_pos_saved_user_created", "positivity_saved_thoughts", ["user_id", "created_at"])

    if "positivity_challenge_completions" not in existing_tables:
        op.create_table(
            "positivity_challenge_completions",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("generated_item_id", sa.String(length=36), nullable=False),
            sa.Column("completed_date", sa.Date(), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["generated_item_id"], ["positivity_generated_items.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("user_id", "generated_item_id", name="uq_pos_challenge_user_item"),
        )
        op.create_index(
            "ix_positivity_challenge_completions_user_id",
            "positivity_challenge_completions",
            ["user_id"],
        )
        op.create_index(
            "ix_positivity_challenge_completions_generated_item_id",
            "positivity_challenge_completions",
            ["generated_item_id"],
        )
        op.create_index(
            "ix_positivity_challenge_completions_completed_date",
            "positivity_challenge_completions",
            ["completed_date"],
        )
        op.create_index(
            "ix_pos_challenge_user_done",
            "positivity_challenge_completions",
            ["user_id", "completed_at"],
        )

    if "gratitude_journal_entries" not in existing_tables:
        op.create_table(
            "gratitude_journal_entries",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("session_date", sa.Date(), nullable=False),
            sa.Column("slot_number", sa.Integer(), nullable=False),
            sa.Column("prompt_text", sa.String(length=280), nullable=True),
            sa.Column("entry_text", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("slot_number BETWEEN 1 AND 3", name="ck_gratitude_slot_range"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("user_id", "session_date", "slot_number", name="uq_gratitude_user_date_slot"),
        )
        op.create_index("ix_gratitude_journal_entries_user_id", "gratitude_journal_entries", ["user_id"])
        op.create_index("ix_gratitude_journal_entries_session_date", "gratitude_journal_entries", ["session_date"])
        op.create_index("ix_gratitude_user_date", "gratitude_journal_entries", ["user_id", "session_date"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for table_name in [
        "gratitude_journal_entries",
        "positivity_challenge_completions",
        "positivity_saved_thoughts",
        "positivity_generated_items",
    ]:
        if table_name in existing_tables:
            op.drop_table(table_name)
