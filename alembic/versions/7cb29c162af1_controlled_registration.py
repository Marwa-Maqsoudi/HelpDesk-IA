"""Store pending visitor requests for controlled registration."""

import sqlalchemy as sa
from alembic import op

revision = "7cb29c162af1"
down_revision = "2eb8ad74c921"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("auth_version", sa.Integer(), server_default="0", nullable=False))
    op.add_column("users", sa.Column(
        "invitation_reactivation_allowed", sa.Boolean(), server_default=sa.false(), nullable=False
    ))
    op.alter_column("organization_requests", "requested_by", nullable=True)
    for name, length in (
        ("applicant_name", 150),
        ("applicant_email", 255),
        ("applicant_password_hash", 255),
        ("slug", 100),
        ("logo_url", 500),
    ):
        op.add_column("organization_requests", sa.Column(name, sa.String(length)))
    op.create_index(
        "uq_organization_requests_pending_applicant",
        "organization_requests",
        ["applicant_email"],
        unique=True,
        postgresql_where=sa.text("status = 'pending' AND applicant_email IS NOT NULL"),
    )


def downgrade():
    op.drop_column("users", "auth_version")
    op.drop_column("users", "invitation_reactivation_allowed")
    op.alter_column("organization_requests", "requested_by", nullable=False)
    op.drop_index("uq_organization_requests_pending_applicant", table_name="organization_requests")
    for name in ("applicant_name", "applicant_email", "applicant_password_hash", "slug", "logo_url"):
        op.drop_column("organization_requests", name)
