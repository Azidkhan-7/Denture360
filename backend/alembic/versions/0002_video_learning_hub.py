"""Add Video Learning Hub tables and seed the 8 default categories.

Additive migration ONLY — leaves educational_content and all existing tables
and production rows completely untouched.

Revision ID: 0002_video_learning_hub
Revises: 0001_initial_schema
Create Date: 2026-12-26
"""

from datetime import datetime, timezone
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "0002_video_learning_hub"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DEFAULT_VIDEO_CATEGORIES = [
    (
        "denture-cleaning-hygiene",
        "Denture Cleaning & Hygiene",
        "Gentle daily brushing, soaking, and safe cleanser techniques for complete and partial dentures.",
        "sparkles",
        1,
    ),
    (
        "wear-remove-dentures",
        "How to Wear & Remove Dentures",
        "Step-by-step guidance for inserting, seating, and removing dentures safely without bending clasps.",
        "hand",
        2,
    ),
    (
        "eating-speaking-dentures",
        "Eating & Speaking with Dentures",
        "Practical tips for comfortable chewing, balanced biting, and clear speech during adaptation.",
        "utensils",
        3,
    ),
    (
        "denture-maintenance",
        "Denture Maintenance",
        "Overnight storage, routine dental check-ups, relining signs, and protecting acrylic and metal frames.",
        "wrench",
        4,
    ),
    (
        "common-denture-problems",
        "Common Denture Problems",
        "Understanding soreness, looseness, clicking, irritation spots, and when to see your dentist.",
        "alert-circle",
        5,
    ),
    (
        "types-of-dentures",
        "Understanding Different Types of Dentures",
        "Compare complete dentures, cobalt-chromium RPDs, acrylic partials, and implant-supported options.",
        "layers",
        6,
    ),
    (
        "oral-health-gum-care",
        "Oral Health & Gum Care",
        "Caring for gums, tongue, palate, and remaining natural anchor teeth for long-term comfort.",
        "heart-pulse",
        7,
    ),
    (
        "tips-new-patients",
        "Tips for New Denture Patients",
        "Calm encouragement, early adjustment expectations, and routines for first-time denture wearers.",
        "compass",
        8,
    ),
]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "video_categories" not in existing_tables:
        op.create_table(
            "video_categories",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("slug", sa.String(length=80), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.String(length=320), nullable=False),
            sa.Column("icon_key", sa.String(length=40), nullable=False, server_default="play-circle"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("slug", name="uq_video_categories_slug"),
        )
        op.create_index("ix_video_categories_slug", "video_categories", ["slug"], unique=True)

    if "educational_videos" not in existing_tables:
        op.create_table(
            "educational_videos",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("youtube_video_id", sa.String(length=20), nullable=False),
            sa.Column("category_id", sa.String(length=36), nullable=False),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("thumbnail_url", sa.String(length=500), nullable=False),
            sa.Column("channel_name", sa.String(length=180), nullable=False),
            sa.Column("channel_id", sa.String(length=80), nullable=True),
            sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duration_label", sa.String(length=20), nullable=False, server_default="0:00"),
            sa.Column("published_at_youtube", sa.DateTime(timezone=True), nullable=True),
            sa.Column("is_embeddable", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("availability_status", sa.String(length=24), nullable=False, server_default="available"),
            sa.Column("source_credibility_note", sa.String(length=240), nullable=True),
            sa.Column(
                "disclaimer",
                sa.String(length=360),
                nullable=False,
                server_default="Videos are for general educational purposes and do not replace professional dental consultation.",
            ),
            sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("approved_by_user_id", sa.String(length=36), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("metadata_refreshed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "availability_status IN ('available','unavailable','restricted')",
                name="ck_edu_videos_availability",
            ),
            sa.ForeignKeyConstraint(["category_id"], ["video_categories.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.UniqueConstraint("youtube_video_id", name="uq_educational_videos_yt_id"),
        )
        op.create_index("ix_educational_videos_youtube_video_id", "educational_videos", ["youtube_video_id"], unique=True)
        op.create_index("ix_educational_videos_category_id", "educational_videos", ["category_id"])
        op.create_index("ix_educational_videos_is_featured", "educational_videos", ["is_featured"])
        op.create_index("ix_educational_videos_is_published", "educational_videos", ["is_published"])
        op.create_index(
            "ix_edu_videos_pub_feat_cat",
            "educational_videos",
            ["is_published", "is_featured", "category_id"],
        )

    if "user_saved_videos" not in existing_tables:
        op.create_table(
            "user_saved_videos",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("video_id", sa.String(length=36), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["video_id"], ["educational_videos.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("user_id", "video_id", name="uq_user_saved_video"),
        )
        op.create_index("ix_user_saved_videos_user_id", "user_saved_videos", ["user_id"])
        op.create_index("ix_user_saved_videos_video_id", "user_saved_videos", ["video_id"])
        op.create_index("ix_user_saved_videos_user_created", "user_saved_videos", ["user_id", "created_at"])

    if "video_watch_history" not in existing_tables:
        op.create_table(
            "video_watch_history",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("video_id", sa.String(length=36), nullable=False),
            sa.Column("watch_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("last_watched_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["video_id"], ["educational_videos.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("user_id", "video_id", name="uq_user_video_watch"),
        )
        op.create_index("ix_video_watch_history_user_id", "video_watch_history", ["user_id"])
        op.create_index("ix_video_watch_history_video_id", "video_watch_history", ["video_id"])
        op.create_index("ix_video_watch_history_user_last", "video_watch_history", ["user_id", "last_watched_at"])

    if "user_video_completions" not in existing_tables:
        op.create_table(
            "user_video_completions",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("video_id", sa.String(length=36), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["video_id"], ["educational_videos.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("user_id", "video_id", name="uq_user_video_completion"),
        )
        op.create_index("ix_user_video_completions_user_id", "user_video_completions", ["user_id"])
        op.create_index("ix_user_video_completions_video_id", "user_video_completions", ["video_id"])
        op.create_index("ix_user_video_completions_user_done", "user_video_completions", ["user_id", "completed_at"])

    if "youtube_search_cache" not in existing_tables:
        op.create_table(
            "youtube_search_cache",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("query_hash", sa.String(length=64), nullable=False),
            sa.Column("query_text", sa.String(length=240), nullable=False),
            sa.Column("max_results", sa.Integer(), nullable=False, server_default="10"),
            sa.Column("response_json", sa.Text(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("query_hash", name="uq_youtube_search_cache_hash"),
        )
        op.create_index("ix_youtube_search_cache_query_hash", "youtube_search_cache", ["query_hash"], unique=True)
        op.create_index("ix_youtube_search_cache_expires_at", "youtube_search_cache", ["expires_at"])
        op.create_index("ix_yt_cache_created", "youtube_search_cache", ["created_at"])

    # Idempotently seed the 8 Video Learning Hub categories
    video_categories = sa.table(
        "video_categories",
        sa.column("id", sa.String),
        sa.column("slug", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("icon_key", sa.String),
        sa.column("sort_order", sa.Integer),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )
    now = datetime.now(timezone.utc)
    existing_slugs = {
        row[0] for row in bind.execute(sa.select(video_categories.c.slug)).fetchall()
    }
    rows_to_insert = [
        {
            "id": str(uuid.uuid4()),
            "slug": slug,
            "name": name,
            "description": description,
            "icon_key": icon_key,
            "sort_order": sort_order,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        for slug, name, description, icon_key, sort_order in DEFAULT_VIDEO_CATEGORIES
        if slug not in existing_slugs
    ]
    if rows_to_insert:
        op.bulk_insert(video_categories, rows_to_insert)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for table_name in [
        "youtube_search_cache",
        "user_video_completions",
        "video_watch_history",
        "user_saved_videos",
        "educational_videos",
        "video_categories",
    ]:
        if table_name in existing_tables:
            op.drop_table(table_name)
