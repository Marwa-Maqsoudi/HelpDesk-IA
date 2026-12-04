"""Ticket workflow, durable processing and explicit publication."""

from alembic import op

revision = "a34611d90c52"
down_revision = "a2189d70c415"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE tickets DROP CONSTRAINT ck_ticket_status")
    op.execute("UPDATE tickets SET status = 'pending' WHERE status = 'open'")
    op.execute("ALTER TABLE tickets ADD CONSTRAINT ck_ticket_status CHECK (status IN ('pending','in_progress','resolved','closed'))")
    op.execute("ALTER TABLE tickets ADD COLUMN workflow_cycle INTEGER DEFAULT 0 NOT NULL")
    op.execute("ALTER TABLE tickets ADD COLUMN archived_by INTEGER REFERENCES users(id) ON DELETE SET NULL")
    op.execute("ALTER TABLE ticket_answers ADD COLUMN content JSON")
    op.execute("ALTER TABLE ticket_answers ADD COLUMN workflow_cycle INTEGER")
    op.execute("ALTER TABLE ticket_answers ADD COLUMN validated_by INTEGER REFERENCES users(id) ON DELETE SET NULL")
    op.execute("ALTER TABLE ticket_answers ADD COLUMN validated_at TIMESTAMPTZ")
    op.execute("""CREATE TABLE ticket_events (
	id SERIAL NOT NULL,
	ticket_id INTEGER NOT NULL,
	organization_id INTEGER NOT NULL,
	kind VARCHAR(32) NOT NULL,
	actor_type VARCHAR(12) NOT NULL,
	actor_id INTEGER,
	details JSON NOT NULL,
	public BOOLEAN NOT NULL,
	at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(ticket_id) REFERENCES tickets (id),
	FOREIGN KEY(organization_id) REFERENCES organizations (id),
	FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
)""")
    op.execute("""CREATE INDEX ix_ticket_events_scope ON ticket_events (organization_id, ticket_id, id)""")
    op.execute("""CREATE TABLE ticket_publications (
	id SERIAL NOT NULL,
	ticket_id INTEGER NOT NULL,
	answer_id INTEGER NOT NULL,
	cycle INTEGER NOT NULL,
	text TEXT NOT NULL,
	actor_id INTEGER,
	at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_ticket_publication_cycle UNIQUE (ticket_id, cycle),
	FOREIGN KEY(ticket_id) REFERENCES tickets (id),
	UNIQUE (answer_id),
	FOREIGN KEY(answer_id) REFERENCES ticket_answers (id),
	FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
)""")
    op.execute("""CREATE TABLE ticket_processing (
	ticket_id INTEGER NOT NULL,
	state VARCHAR(16) NOT NULL,
	stage VARCHAR(16) NOT NULL,
	revision VARCHAR(32) NOT NULL,
	attempts INTEGER NOT NULL,
	due_at TIMESTAMP WITH TIME ZONE NOT NULL,
	lease_until TIMESTAMP WITH TIME ZONE,
	result VARCHAR(24),
	error_code VARCHAR(40),
	passages JSON,
	PRIMARY KEY (ticket_id),
	FOREIGN KEY(ticket_id) REFERENCES tickets (id)
)""")
    op.execute("""CREATE INDEX ix_ticket_processing_due_at ON ticket_processing (due_at)""")
    op.execute("""CREATE TABLE ticket_notices (
	event_id INTEGER NOT NULL,
	audience VARCHAR(12) NOT NULL,
	recipient_id INTEGER,
	sent_at TIMESTAMP WITH TIME ZONE,
	attempts INTEGER NOT NULL,
	due_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (event_id),
	FOREIGN KEY(event_id) REFERENCES ticket_events (id),
	FOREIGN KEY(recipient_id) REFERENCES users (id) ON DELETE SET NULL
)""")
    op.execute("""CREATE INDEX ix_ticket_notices_due_at ON ticket_notices (due_at)""")
    op.execute("ALTER TABLE ticket_publications ADD COLUMN content JSON")
    op.execute("ALTER TABLE tickets ADD COLUMN latest_publication_id INTEGER CONSTRAINT fk_latest_ticket_publication REFERENCES ticket_publications(id)")


def downgrade():
    raise RuntimeError("Les publications et événements imposent une reprise vers l’avant.")
