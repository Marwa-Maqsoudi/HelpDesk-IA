"""Track business revisions and obsolete IA proposals after A3."""
import sqlalchemy as sa
from alembic import op

revision = "b6c9e203f471"
down_revision = "a34611d90c52"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tickets", sa.Column("business_version", sa.Integer(), server_default="1", nullable=False))
    op.add_column("ticket_answers", sa.Column("obsolete_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ticket_answers", sa.Column("rag_dependencies", sa.JSON(), nullable=True))


def downgrade():
    raise RuntimeError("Les révisions métier et l’invalidation des propositions imposent une reprise vers l’avant.")
