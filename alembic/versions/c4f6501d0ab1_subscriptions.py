"""Free and Pro billing and quota backfill."""

from alembic import op

revision = "c4f6501d0ab1"
down_revision = "5abdaab39a71"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE plans (
	code VARCHAR(8) NOT NULL,
	name VARCHAR(20) NOT NULL,
	price NUMERIC(8, 2) NOT NULL,
	currency VARCHAR(3) NOT NULL,
	tickets INTEGER NOT NULL,
	documents INTEGER NOT NULL,
	admins INTEGER NOT NULL,
	agents INTEGER NOT NULL,
	dashboard VARCHAR(20) NOT NULL,
	PRIMARY KEY (code)
)""")
    op.execute("""CREATE TABLE subscriptions (
	organization_id INTEGER NOT NULL,
	plan_code VARCHAR(8) NOT NULL,
	starts_at TIMESTAMP WITH TIME ZONE NOT NULL,
	ends_at TIMESTAMP WITH TIME ZONE,
	admin_selection_required BOOLEAN DEFAULT FALSE NOT NULL,
	agent_selection_required BOOLEAN DEFAULT FALSE NOT NULL,
	document_selection_required BOOLEAN DEFAULT FALSE NOT NULL,
	cancel_at_end BOOLEAN NOT NULL,
	PRIMARY KEY (organization_id),
	CONSTRAINT ck_subscription_period CHECK ((plan_code = 'free' AND ends_at IS NULL AND NOT cancel_at_end) OR (plan_code = 'pro' AND ends_at IS NOT NULL AND ends_at > starts_at)),
	FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE CASCADE,
	FOREIGN KEY(plan_code) REFERENCES plans (code)
)""")
    op.execute("""CREATE INDEX ix_subscriptions_ends_at ON subscriptions (ends_at)""")
    op.execute("""CREATE TABLE monthly_usage (
	organization_id INTEGER NOT NULL,
	month DATE NOT NULL,
	tickets INTEGER NOT NULL,
	PRIMARY KEY (organization_id, month),
	CONSTRAINT ck_monthly_usage_tickets CHECK (tickets >= 0),
	FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE CASCADE
)""")
    op.execute("""CREATE TABLE simulated_payments (
	id SERIAL NOT NULL,
	organization_id INTEGER NOT NULL,
	actor_id INTEGER,
	mode VARCHAR(10) DEFAULT 'academic' NOT NULL,
	operation VARCHAR(10) NOT NULL,
	status VARCHAR(10) NOT NULL,
	amount NUMERIC(8, 2) NOT NULL,
	currency VARCHAR(3) NOT NULL,
	reference VARCHAR(36) NOT NULL,
	idempotency_key VARCHAR(128) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	confirmed_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	CONSTRAINT uq_simulated_payment_key UNIQUE (organization_id, idempotency_key),
    CONSTRAINT ck_simulated_payment_result CHECK (operation IN ('upgrade', 'renew') AND status IN ('success', 'failed')),
    CONSTRAINT ck_simulated_payment_mode CHECK (mode = 'academic' AND amount >= 0),
	FOREIGN KEY(organization_id) REFERENCES subscriptions (organization_id) ON DELETE CASCADE,
	FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL,
	UNIQUE (reference)
)""")
    op.execute("""CREATE INDEX ix_simulated_payments_organization_id ON simulated_payments (organization_id)""")
    op.execute("""CREATE TABLE subscription_history (
	id SERIAL NOT NULL,
	organization_id INTEGER NOT NULL,
	actor_id INTEGER,
	payment_id INTEGER,
	old_plan VARCHAR(8),
	new_plan VARCHAR(8) NOT NULL,
	event VARCHAR(24) NOT NULL,
	occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
	period_end TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(organization_id) REFERENCES subscriptions (organization_id) ON DELETE CASCADE,
	FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(payment_id) REFERENCES simulated_payments (id) ON DELETE SET NULL,
	FOREIGN KEY(old_plan) REFERENCES plans (code),
	FOREIGN KEY(new_plan) REFERENCES plans (code)
)""")
    op.execute("""CREATE INDEX ix_subscription_history_organization_id ON subscription_history (organization_id)""")
    op.execute("""CREATE TABLE subscription_notifications (
	id SERIAL NOT NULL,
	organization_id INTEGER NOT NULL,
	key VARCHAR(128) NOT NULL,
	event VARCHAR(24) NOT NULL,
	subject VARCHAR(160) NOT NULL,
	body VARCHAR(2500) NOT NULL,
	due_at TIMESTAMP WITH TIME ZONE NOT NULL,
	sent_at TIMESTAMP WITH TIME ZONE,
	canceled BOOLEAN NOT NULL,
	attempts INTEGER NOT NULL,
	last_error VARCHAR(100),
	PRIMARY KEY (id),
	FOREIGN KEY(organization_id) REFERENCES subscriptions (organization_id) ON DELETE CASCADE,
	UNIQUE (key)
)""")
    op.execute("""CREATE INDEX ix_subscription_notifications_due_at ON subscription_notifications (due_at)""")
    op.execute("""CREATE INDEX ix_subscription_notifications_organization_id ON subscription_notifications (organization_id)""")
    op.execute("""INSERT INTO plans (code, name, price, currency, tickets, documents, admins, agents, dashboard) VALUES ('free', 'Free', 0.00, 'MAD', 200, 20, 1, 1, 'standard'), ('pro', 'Pro', 99.00, 'MAD', 10000, 500, 5, 20, 'advanced')""")
    op.execute("""ALTER TABLE organization_members ADD COLUMN quota_suspended BOOLEAN DEFAULT FALSE NOT NULL""")
    op.execute("""ALTER TABLE knowledge_documents ADD COLUMN quota_suspended BOOLEAN DEFAULT FALSE NOT NULL""")
    op.execute("""DROP INDEX uq_one_active_member_per_organization""")
    op.execute("""INSERT INTO subscriptions (organization_id, plan_code, starts_at, cancel_at_end) SELECT id, 'free', CURRENT_TIMESTAMP, FALSE FROM organizations""")
    op.execute("""INSERT INTO subscription_history (organization_id, old_plan, new_plan, event, occurred_at) SELECT id, NULL, 'free', 'initial_free', CURRENT_TIMESTAMP FROM organizations""")
    op.execute("""INSERT INTO monthly_usage (organization_id, month, tickets)
       SELECT organization_id, date_trunc('month', created_at AT TIME ZONE 'UTC')::date, count(*)
       FROM tickets GROUP BY 1, 2""")
    op.execute("""UPDATE organization_members SET quota_suspended = TRUE WHERE id IN (
       SELECT m.id FROM organization_members m JOIN users u ON u.id = m.user_id
       JOIN (SELECT m2.organization_id, m2.role FROM organization_members m2
             JOIN users u2 ON u2.id = m2.user_id
             WHERE m2.is_active AND u2.is_active AND m2.role IN ('admin', 'member')
             GROUP BY m2.organization_id, m2.role HAVING count(*) > 1) overflow
       ON overflow.organization_id = m.organization_id AND overflow.role = m.role
       WHERE m.is_active AND u.is_active)""")
    op.execute("""UPDATE knowledge_documents SET quota_suspended = TRUE, processing_token = NULL,
       status = CASE WHEN status = 'processing' THEN 'pending' ELSE status END
       WHERE is_active AND organization_id IN (SELECT organization_id FROM knowledge_documents
       WHERE is_active GROUP BY organization_id HAVING count(*) > (SELECT documents FROM plans WHERE code = 'free'))""")
    op.execute("""UPDATE subscriptions AS s SET
       admin_selection_required = EXISTS (SELECT 1 FROM organization_members m
           WHERE m.organization_id = s.organization_id AND m.role = 'admin' AND m.quota_suspended),
       agent_selection_required = EXISTS (SELECT 1 FROM organization_members m
           WHERE m.organization_id = s.organization_id AND m.role = 'member' AND m.quota_suspended),
       document_selection_required = EXISTS (SELECT 1 FROM knowledge_documents d
           WHERE d.organization_id = s.organization_id AND d.quota_suspended)""")
    op.execute("""CREATE INDEX ix_organization_members_quota ON organization_members (organization_id, role) WHERE is_active AND NOT quota_suspended""")

    op.execute("""CREATE FUNCTION enforce_subscription_quota() RETURNS trigger
       LANGUAGE plpgsql AS $quota$
       DECLARE cap integer;
               occupied bigint;
       BEGIN
           IF NOT NEW.is_active OR NEW.quota_suspended THEN RETURN NEW; END IF;
           IF TG_TABLE_NAME = 'organization_members' THEN
               IF NEW.role = 'owner' THEN RETURN NEW; END IF;
               IF TG_OP = 'UPDATE' THEN
                   IF OLD.is_active AND NOT OLD.quota_suspended
                      AND OLD.organization_id = NEW.organization_id AND OLD.role = NEW.role
                      AND OLD.user_id = NEW.user_id THEN RETURN NEW; END IF;
               END IF;
           ELSIF TG_OP = 'UPDATE' THEN
               IF OLD.is_active AND NOT OLD.quota_suspended
                  AND OLD.organization_id = NEW.organization_id THEN RETURN NEW; END IF;
           END IF;

           PERFORM id FROM organizations WHERE id = NEW.organization_id FOR UPDATE;
           IF TG_TABLE_NAME = 'organization_members' THEN
               IF NOT EXISTS (SELECT 1 FROM users WHERE id = NEW.user_id AND is_active)
               THEN RETURN NEW; END IF;
               SELECT CASE WHEN NEW.role = 'admin' THEN p.admins ELSE p.agents END INTO cap
               FROM plans p WHERE p.code = COALESCE((
                   SELECT CASE WHEN plan_code = 'pro' AND ends_at > clock_timestamp() THEN 'pro' ELSE 'free' END
                   FROM subscriptions WHERE organization_id = NEW.organization_id
               ), 'free');
               SELECT count(*) INTO occupied FROM organization_members m JOIN users u ON u.id = m.user_id
               WHERE m.organization_id = NEW.organization_id AND m.role = NEW.role
                 AND m.is_active AND NOT m.quota_suspended AND u.is_active AND m.id IS DISTINCT FROM NEW.id;
           ELSE
               SELECT p.documents INTO cap FROM plans p WHERE p.code = COALESCE((
                   SELECT CASE WHEN plan_code = 'pro' AND ends_at > clock_timestamp() THEN 'pro' ELSE 'free' END
                   FROM subscriptions WHERE organization_id = NEW.organization_id
               ), 'free');
               SELECT count(*) INTO occupied FROM knowledge_documents d
               WHERE d.organization_id = NEW.organization_id AND d.is_active AND NOT d.quota_suspended
                 AND d.id IS DISTINCT FROM NEW.id;
           END IF;
           IF cap IS NULL OR occupied >= cap THEN
               RAISE EXCEPTION 'Subscription quota reached' USING ERRCODE = '23514',
                   CONSTRAINT = 'ck_subscription_operational_quota';
           END IF;
           RETURN NEW;
       END;
       $quota$""")
    op.execute("""CREATE TRIGGER guard_membership_quota
       BEFORE INSERT OR UPDATE OF organization_id, user_id, role, is_active, quota_suspended
       ON organization_members FOR EACH ROW EXECUTE FUNCTION enforce_subscription_quota()""")
    op.execute("""CREATE TRIGGER guard_document_quota
       BEFORE INSERT OR UPDATE OF organization_id, is_active, quota_suspended
       ON knowledge_documents FOR EACH ROW EXECUTE FUNCTION enforce_subscription_quota()""")


def downgrade():
    raise RuntimeError("Subscription audit and quota data require a forward-only migration.")
