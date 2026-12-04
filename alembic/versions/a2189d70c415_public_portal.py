"""Add the external customer portal without rewriting historical tickets."""

from alembic import op

revision = "a2189d70c415"
down_revision = "c4f6501d0ab1"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE organizations ADD COLUMN public_description TEXT")
    op.execute("ALTER TABLE organizations ADD COLUMN managed_logo_key VARCHAR(36) UNIQUE")
    op.execute("ALTER TABLE tickets ADD COLUMN portal_origin VARCHAR(16)")
    op.execute("""CREATE TABLE public_deposits (
	id SERIAL NOT NULL,
	organization_id INTEGER NOT NULL,
	email VARCHAR(255) NOT NULL,
	name VARCHAR(150),
	subject VARCHAR(255) NOT NULL,
	description TEXT NOT NULL,
	locale VARCHAR(2) NOT NULL,
	confirmation_hash VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	confirmed_at TIMESTAMP WITH TIME ZONE,
	ticket_id INTEGER,
	PRIMARY KEY (id),
	FOREIGN KEY(organization_id) REFERENCES organizations (id),
	UNIQUE (confirmation_hash),
	UNIQUE (ticket_id),
	FOREIGN KEY(ticket_id) REFERENCES tickets (id)
)""")
    op.execute("""CREATE INDEX ix_public_deposits_expires_at ON public_deposits (expires_at)""")
    op.execute("""CREATE INDEX ix_public_deposits_organization_id ON public_deposits (organization_id)""")
    op.execute("""CREATE TABLE public_tracking (
	ticket_id INTEGER NOT NULL,
	reference VARCHAR(32) NOT NULL,
	verified_email VARCHAR(255) NOT NULL,
	locale VARCHAR(2) NOT NULL,
	link_hash VARCHAR(64) NOT NULL,
	link_expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	last_recovery_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (ticket_id),
	FOREIGN KEY(ticket_id) REFERENCES tickets (id),
	UNIQUE (reference),
	UNIQUE (link_hash)
)""")
    op.execute("""CREATE TABLE public_tracking_sessions (
	session_hash VARCHAR(64) NOT NULL,
	ticket_id INTEGER NOT NULL,
	link_hash VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (session_hash),
	FOREIGN KEY(ticket_id) REFERENCES public_tracking (ticket_id)
)""")
    op.execute("""CREATE INDEX ix_public_tracking_sessions_expires_at ON public_tracking_sessions (expires_at)""")
    op.execute("""CREATE INDEX ix_public_tracking_sessions_ticket_id ON public_tracking_sessions (ticket_id)""")
    op.execute("""CREATE TABLE portal_mail (
	id SERIAL NOT NULL,
	dedup_key VARCHAR(80) NOT NULL,
	kind VARCHAR(16) NOT NULL,
	deposit_id INTEGER,
	ticket_id INTEGER,
	nonce VARCHAR(64),
	token_hash VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	due_at TIMESTAMP WITH TIME ZONE NOT NULL,
	sent_at TIMESTAMP WITH TIME ZONE,
	attempts INTEGER NOT NULL,
	last_error VARCHAR(100),
	PRIMARY KEY (id),
	CONSTRAINT uq_portal_mail_dedup UNIQUE (dedup_key),
	FOREIGN KEY(deposit_id) REFERENCES public_deposits (id),
	FOREIGN KEY(ticket_id) REFERENCES public_tracking (ticket_id)
)""")
    op.execute("""CREATE INDEX ix_portal_mail_due_at ON portal_mail (due_at)""")
    op.execute("""CREATE INDEX ix_portal_mail_ticket_id ON portal_mail (ticket_id)""")


def downgrade():
    raise RuntimeError("Portal data require a forward-only migration.")
