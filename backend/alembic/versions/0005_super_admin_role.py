"""Add SUPER_ADMIN role support, users.admin_code, and doctor documents_requested status.

Additive & non-destructive migration:
- Adds nullable unique column `users.admin_code` (NULL for all existing users).
- Extends `ck_users_role` to permit 'SUPER_ADMIN' alongside existing roles.
- Extends `ck_doctors_verification_status` to permit 'documents_requested'.
- Leaves all existing rows completely untouched.

Revision ID: 0005_super_admin_role
Revises: 0004_nutrition_meal_planner
Create Date: 2027-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_super_admin_role"
down_revision: Union[str, None] = "0004_nutrition_meal_planner"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW_ROLES_CHECK = "role IN ('patient','doctor','caregiver','admin','SUPER_ADMIN')"
_OLD_ROLES_CHECK = "role IN ('patient','doctor','caregiver','admin')"
_NEW_DOC_STATUS_CHECK = (
    "verification_status IN ('pending','verified','rejected','suspended','documents_requested')"
)
_OLD_DOC_STATUS_CHECK = "verification_status IN ('pending','verified','rejected','suspended')"


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    inspector = sa.inspect(bind)
    user_cols = {c["name"] for c in inspector.get_columns("users")}
    user_indexes = {idx["name"] for idx in inspector.get_indexes("users")}

    if dialect == "sqlite":
        with op.batch_alter_table("users") as batch_op:
            if "admin_code" not in user_cols:
                batch_op.add_column(sa.Column("admin_code", sa.String(length=32), nullable=True))
            try:
                batch_op.drop_constraint("ck_users_role", type_="check")
            except Exception:
                pass
            batch_op.create_check_constraint("ck_users_role", _NEW_ROLES_CHECK)
            if "ix_users_admin_code" not in user_indexes:
                batch_op.create_index("ix_users_admin_code", ["admin_code"], unique=True)

        with op.batch_alter_table("doctors") as batch_op:
            try:
                batch_op.drop_constraint("ck_doctors_verification_status", type_="check")
            except Exception:
                pass
            batch_op.create_check_constraint("ck_doctors_verification_status", _NEW_DOC_STATUS_CHECK)
        return

    # PostgreSQL / other SQLAlchemy dialects
    if "admin_code" not in user_cols:
        op.add_column("users", sa.Column("admin_code", sa.String(length=32), nullable=True))
    if "ix_users_admin_code" not in user_indexes:
        op.create_index("ix_users_admin_code", "users", ["admin_code"], unique=True)

    op.drop_constraint("ck_users_role", "users", type_="check")
    op.create_check_constraint("ck_users_role", "users", _NEW_ROLES_CHECK)

    op.drop_constraint("ck_doctors_verification_status", "doctors", type_="check")
    op.create_check_constraint("ck_doctors_verification_status", "doctors", _NEW_DOC_STATUS_CHECK)


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name

    # Fail safely instead of deleting or breaking existing rows
    sa_count = bind.execute(sa.text("SELECT COUNT(*) FROM users WHERE role = 'SUPER_ADMIN'")).scalar() or 0
    if sa_count > 0:
        raise RuntimeError(
            "Cannot downgrade 0005_super_admin_role while SUPER_ADMIN users exist."
        )
    doc_req_count = (
        bind.execute(
            sa.text("SELECT COUNT(*) FROM doctors WHERE verification_status = 'documents_requested'")
        ).scalar()
        or 0
    )
    if doc_req_count > 0:
        raise RuntimeError(
            "Cannot downgrade 0005_super_admin_role while doctors have status 'documents_requested'."
        )

    if dialect == "sqlite":
        with op.batch_alter_table("doctors") as batch_op:
            batch_op.drop_constraint("ck_doctors_verification_status", type_="check")
            batch_op.create_check_constraint("ck_doctors_verification_status", _OLD_DOC_STATUS_CHECK)
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_index("ix_users_admin_code")
            batch_op.drop_column("admin_code")
            batch_op.drop_constraint("ck_users_role", type_="check")
            batch_op.create_check_constraint("ck_users_role", _OLD_ROLES_CHECK)
        return

    op.drop_constraint("ck_doctors_verification_status", "doctors", type_="check")
    op.create_check_constraint("ck_doctors_verification_status", "doctors", _OLD_DOC_STATUS_CHECK)

    op.drop_constraint("ck_users_role", "users", type_="check")
    op.create_check_constraint("ck_users_role", "users", _OLD_ROLES_CHECK)

    op.drop_index("ix_users_admin_code", table_name="users")
    op.drop_column("users", "admin_code")
