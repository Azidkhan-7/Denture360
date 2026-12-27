"""Add Nutrition & AI Meal Planner Phase 1 tables (additive only).

Leaves all existing production tables and rows completely untouched.

Revision ID: 0004_nutrition_meal_planner
Revises: 0003_daily_positivity_gemini
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_nutrition_meal_planner"
down_revision: Union[str, None] = "0003_daily_positivity_gemini"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "nutrition_profiles" not in existing_tables:
        op.create_table(
            "nutrition_profiles",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("patient_id", sa.String(length=36), nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("has_implant_supported", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("denture_stage", sa.String(length=24), nullable=False, server_default="adjusting"),
            sa.Column("chewing_comfort", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("food_discomfort", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("swallowing_difficulty", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("food_tolerance_notes", sa.Text(), nullable=True),
            sa.Column("clinician_max_texture", sa.String(length=24), nullable=True),
            sa.Column("dietary_pattern", sa.String(length=24), nullable=False, server_default="vegetarian"),
            sa.Column("jain_preference", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("preferred_cuisines_json", sa.Text(), nullable=False, server_default='["Indian"]'),
            sa.Column("food_dislikes_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("available_ingredients_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("meal_prep_preference", sa.String(length=120), nullable=True),
            sa.Column("food_allergies_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("intolerances_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("medical_flags_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("clinician_restrictions", sa.Text(), nullable=True),
            sa.Column("nutrition_consent_given", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("share_with_caregiver", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("height_cm", sa.Float(), nullable=True),
            sa.Column("weight_kg", sa.Float(), nullable=True),
            sa.Column("activity_level", sa.String(length=24), nullable=False, server_default="light"),
            sa.Column("nutritional_goal", sa.String(length=48), nullable=False, server_default="maintain"),
            sa.Column("meals_per_day", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("budget_tier", sa.String(length=16), nullable=False, server_default="low"),
            sa.Column("weekly_budget_amount", sa.Float(), nullable=True),
            sa.Column("cooking_ability", sa.String(length=40), nullable=False, server_default="simple_home_cooking"),
            sa.Column(
                "cooking_equipment_json",
                sa.Text(),
                nullable=False,
                server_default='["stove","pressure_cooker","blender"]',
            ),
            sa.Column("preferred_prep_minutes", sa.Integer(), nullable=False, server_default="30"),
            sa.Column(
                "meal_schedule_json",
                sa.Text(),
                nullable=False,
                server_default='{"breakfast":"08:00","mid_morning":"11:00","lunch":"13:30","evening_snack":"16:30","dinner":"19:30"}',
            ),
            sa.Column("local_food_notes", sa.String(length=240), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "denture_stage IN ('newly_fitted','adjusting','established')",
                name="ck_nutr_prof_denture_stage",
            ),
            sa.CheckConstraint("chewing_comfort >= 1 AND chewing_comfort <= 5", name="ck_nutr_prof_chewing_comfort"),
            sa.CheckConstraint(
                "dietary_pattern IN ('vegetarian','eggetarian','non_vegetarian','vegan')",
                name="ck_nutr_prof_diet",
            ),
            sa.CheckConstraint(
                "activity_level IN ('sedentary','light','moderate','active')",
                name="ck_nutr_prof_activity",
            ),
            sa.CheckConstraint("budget_tier IN ('low','medium','high')", name="ck_nutr_prof_budget"),
            sa.CheckConstraint("meals_per_day >= 3 AND meals_per_day <= 6", name="ck_nutr_prof_meals_per_day"),
            sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("patient_id", name="uq_nutrition_profiles_patient_id"),
            sa.UniqueConstraint("user_id", name="uq_nutrition_profiles_user_id"),
        )
        op.create_index("ix_nutrition_profiles_patient_id", "nutrition_profiles", ["patient_id"])
        op.create_index("ix_nutrition_profiles_user_id", "nutrition_profiles", ["user_id"])

    if "food_items" not in existing_tables:
        op.create_table(
            "food_items",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("food_key", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("category", sa.String(length=40), nullable=False),
            sa.Column("dietary_tags_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("allergens_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("intolerances_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("default_texture", sa.String(length=24), nullable=False),
            sa.Column("cookable_min_texture", sa.String(length=24), nullable=False),
            sa.Column("typical_serving_g", sa.Float(), nullable=False, server_default="100"),
            sa.Column("household_unit", sa.String(length=80), nullable=False, server_default="100g"),
            sa.Column("cost_tier", sa.String(length=16), nullable=False, server_default="low"),
            sa.Column("source_reference", sa.String(length=120), nullable=False),
            sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "default_texture IN ('very_soft','soft_mashable','easy_to_chew','regular')",
                name="ck_food_default_texture",
            ),
            sa.CheckConstraint(
                "cookable_min_texture IN ('very_soft','soft_mashable','easy_to_chew','regular')",
                name="ck_food_min_texture",
            ),
            sa.CheckConstraint("cost_tier IN ('low','medium','high')", name="ck_food_cost_tier"),
            sa.UniqueConstraint("food_key", name="uq_food_items_food_key"),
        )
        op.create_index("ix_food_items_food_key", "food_items", ["food_key"])
        op.create_index("ix_food_items_category", "food_items", ["category"])

    if "food_nutrition" not in existing_tables:
        op.create_table(
            "food_nutrition",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("food_item_id", sa.String(length=36), nullable=False),
            sa.Column("calories_kcal", sa.Float(), nullable=False),
            sa.Column("protein_g", sa.Float(), nullable=False),
            sa.Column("carbs_g", sa.Float(), nullable=False),
            sa.Column("fat_g", sa.Float(), nullable=False),
            sa.Column("fiber_g", sa.Float(), nullable=False, server_default="0"),
            sa.Column("calcium_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("iron_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("sodium_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("potassium_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("vitamin_c_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("vitamin_d_mcg", sa.Float(), nullable=False, server_default="0"),
            sa.ForeignKeyConstraint(["food_item_id"], ["food_items.id"], ondelete="CASCADE"),
            sa.UniqueConstraint("food_item_id", name="uq_food_nutrition_food_item_id"),
        )
        op.create_index("ix_food_nutrition_food_item_id", "food_nutrition", ["food_item_id"])

    if "meal_plans" not in existing_tables:
        op.create_table(
            "meal_plans",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("patient_id", sa.String(length=36), nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("plan_scope", sa.String(length=16), nullable=False),
            sa.Column("plan_date", sa.Date(), nullable=False),
            sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("parent_plan_id", sa.String(length=36), nullable=True),
            sa.Column("max_texture_applied", sa.String(length=24), nullable=False),
            sa.Column("texture_rationale", sa.Text(), nullable=False),
            sa.Column("review_status", sa.String(length=32), nullable=False, server_default="ai_draft"),
            sa.Column("generation_source", sa.String(length=28), nullable=False),
            sa.Column("model_name", sa.String(length=64), nullable=True),
            sa.Column("safety_flags_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("target_calories_kcal", sa.Float(), nullable=True),
            sa.Column("target_protein_g", sa.Float(), nullable=True),
            sa.Column("avg_daily_calories_kcal", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_daily_protein_g", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_daily_carbs_g", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_daily_fat_g", sa.Float(), nullable=False, server_default="0"),
            sa.Column("avg_daily_fiber_g", sa.Float(), nullable=False, server_default="0"),
            sa.Column("disclaimer", sa.String(length=420), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("plan_scope IN ('daily','weekly')", name="ck_meal_plan_scope"),
            sa.CheckConstraint(
                "review_status IN ('ai_draft','needs_clinical_review','clinician_modified','reviewed_approved','rejected')",
                name="ck_meal_plan_review_status",
            ),
            sa.CheckConstraint(
                "generation_source IN ('gemini','validated_composer')",
                name="ck_meal_plan_gen_source",
            ),
            sa.ForeignKeyConstraint(["patient_id"], ["patients.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["parent_plan_id"], ["meal_plans.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_meal_plans_patient_id", "meal_plans", ["patient_id"])
        op.create_index("ix_meal_plans_user_id", "meal_plans", ["user_id"])
        op.create_index("ix_meal_plans_plan_date", "meal_plans", ["plan_date"])
        op.create_index("ix_meal_plans_is_active", "meal_plans", ["is_active"])
        op.create_index("ix_meal_plans_review_status", "meal_plans", ["review_status"])
        op.create_index("ix_meal_plans_patient_scope_active", "meal_plans", ["patient_id", "plan_scope", "is_active"])

    if "meal_plan_items" not in existing_tables:
        op.create_table(
            "meal_plan_items",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("meal_plan_id", sa.String(length=36), nullable=False),
            sa.Column("day_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("meal_date", sa.Date(), nullable=False),
            sa.Column("meal_slot", sa.String(length=24), nullable=False),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("meal_name", sa.String(length=200), nullable=False),
            sa.Column("ingredients_json", sa.Text(), nullable=False),
            sa.Column("instructions_json", sa.Text(), nullable=False),
            sa.Column("prep_time_minutes", sa.Integer(), nullable=False, server_default="20"),
            sa.Column("serving_size", sa.String(length=120), nullable=False),
            sa.Column("texture_category", sa.String(length=24), nullable=False),
            sa.Column("chewing_suitability_explanation", sa.Text(), nullable=False),
            sa.Column("calories_kcal", sa.Float(), nullable=False),
            sa.Column("protein_g", sa.Float(), nullable=False),
            sa.Column("carbs_g", sa.Float(), nullable=False),
            sa.Column("fat_g", sa.Float(), nullable=False),
            sa.Column("fiber_g", sa.Float(), nullable=False, server_default="0"),
            sa.Column("calcium_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("iron_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("sodium_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("potassium_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("vitamin_c_mg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("vitamin_d_mcg", sa.Float(), nullable=False, server_default="0"),
            sa.Column("allergen_warnings_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("alternatives_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("safety_status", sa.String(length=24), nullable=False, server_default="validated"),
            sa.Column("review_status", sa.String(length=28), nullable=False, server_default="ai_generated"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "meal_slot IN ('breakfast','mid_morning','lunch','evening_snack','dinner')",
                name="ck_meal_item_slot",
            ),
            sa.CheckConstraint(
                "texture_category IN ('very_soft','soft_mashable','easy_to_chew','regular')",
                name="ck_meal_item_texture",
            ),
            sa.ForeignKeyConstraint(["meal_plan_id"], ["meal_plans.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_meal_plan_items_meal_plan_id", "meal_plan_items", ["meal_plan_id"])
        op.create_index("ix_meal_plan_items_meal_date", "meal_plan_items", ["meal_date"])
        op.create_index("ix_meal_items_plan_day", "meal_plan_items", ["meal_plan_id", "day_index", "sort_order"])

    if "nutrition_generation_logs" not in existing_tables:
        op.create_table(
            "nutrition_generation_logs",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("request_hash", sa.String(length=64), nullable=True),
            sa.Column("generation_type", sa.String(length=24), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False),
            sa.Column("source", sa.String(length=28), nullable=True),
            sa.Column("model_name", sa.String(length=64), nullable=True),
            sa.Column("error_code", sa.String(length=80), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_nutrition_generation_logs_user_id", "nutrition_generation_logs", ["user_id"])
        op.create_index("ix_nutrition_generation_logs_request_hash", "nutrition_generation_logs", ["request_hash"])
        op.create_index("ix_nutr_gen_user_created", "nutrition_generation_logs", ["user_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for table_name in [
        "nutrition_generation_logs",
        "meal_plan_items",
        "meal_plans",
        "food_nutrition",
        "food_items",
        "nutrition_profiles",
    ]:
        if table_name in existing_tables:
            op.drop_table(table_name)
