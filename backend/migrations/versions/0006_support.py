"""Support draft revision and human decision ledger."""

from alembic import op

revision = "0006_support"
down_revision = "0004_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE mock_orders (
        id uuid PRIMARY KEY, reference varchar(128) NOT NULL, product_id uuid NOT NULL REFERENCES products,
        purchase_at date NOT NULL, status text NOT NULL, warranty_start date, warranty_end date,
        CHECK(warranty_end >= warranty_start))""")
    op.execute(
        "CREATE TRIGGER mock_orders_readonly BEFORE UPDATE OR DELETE OR TRUNCATE ON mock_orders FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_mutation()"
    )
    op.execute(
        "ALTER TABLE support_tickets ADD CONSTRAINT ticket_mock_order FOREIGN KEY(mock_order_id) REFERENCES mock_orders"
    )
    op.execute("""CREATE TABLE support_actions (
        id uuid PRIMARY KEY, ticket_id uuid NOT NULL REFERENCES support_tickets, revision integer NOT NULL CHECK(revision>0),
        parent_action_id uuid, status text NOT NULL DEFAULT 'awaiting_approval' CHECK(status IN ('awaiting_approval','approved','rejected','superseded')),
        text text NOT NULL CHECK(btrim(text)<>''), citations jsonb NOT NULL CHECK(jsonb_array_length(citations)>0),
        model_run_id uuid NOT NULL REFERENCES model_runs, retrieval_run_id uuid NOT NULL REFERENCES retrieval_runs,
        actor_id uuid NOT NULL REFERENCES users, created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE(ticket_id,revision), UNIQUE(ticket_id,id),
        FOREIGN KEY(ticket_id,parent_action_id) REFERENCES support_actions(ticket_id,id))""")
    op.execute(
        "CREATE UNIQUE INDEX awaiting_per_ticket ON support_actions(ticket_id) WHERE status='awaiting_approval'"
    )
    op.execute("""CREATE TABLE approvals (
        action_id uuid PRIMARY KEY REFERENCES support_actions, revision integer NOT NULL,
        actor_id uuid NOT NULL REFERENCES users, decision text NOT NULL CHECK(decision IN ('approve','reject')),
        reason text, text_hash char(64) NOT NULL, retrieval_run_id uuid NOT NULL REFERENCES retrieval_runs,
        request_id varchar(64) NOT NULL, idempotency_key varchar(128), created_at timestamptz NOT NULL DEFAULT now(),
        CHECK(decision <> 'reject' OR (reason IS NOT NULL AND btrim(reason)<>'')))""")
    op.execute("""CREATE FUNCTION protect_support_action() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
        IF TG_OP='UPDATE' AND OLD.status='awaiting_approval'
          AND NEW.status IN ('approved','rejected','superseded')
          AND (to_jsonb(OLD)-'status')=(to_jsonb(NEW)-'status')
          AND (NEW.status='superseded' OR EXISTS(SELECT FROM approvals WHERE action_id=OLD.id AND
            decision=CASE NEW.status WHEN 'approved' THEN 'approve' ELSE 'reject' END))
          THEN RETURN NEW; END IF;
        RAISE EXCEPTION 'immutable support revision'; END $$""")
    op.execute(
        "CREATE TRIGGER immutable_action BEFORE UPDATE OR DELETE ON support_actions FOR EACH ROW EXECUTE FUNCTION protect_support_action()"
    )
    for table in ("support_actions", "approvals"):
        events = "TRUNCATE" if table == "support_actions" else "UPDATE OR DELETE OR TRUNCATE"
        op.execute(
            f"CREATE TRIGGER immutable_history BEFORE {events} ON {table} FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_mutation()"
        )

    op.execute("""CREATE FUNCTION support_insert_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE last_action support_actions; actual support_actions;
    BEGIN
      IF TG_TABLE_NAME='support_actions' THEN
        PERFORM 1 FROM support_tickets WHERE id=NEW.ticket_id FOR UPDATE;
        SELECT * INTO last_action FROM support_actions WHERE ticket_id=NEW.ticket_id ORDER BY revision DESC LIMIT 1;
        IF NEW.status<>'awaiting_approval' OR NEW.revision<>coalesce(last_action.revision,0)+1
           OR NEW.parent_action_id IS DISTINCT FROM last_action.id
           OR (last_action.id IS NOT NULL AND last_action.status NOT IN ('rejected','superseded'))
        THEN RAISE EXCEPTION 'invalid revision lineage'; END IF;
      ELSE
        SELECT * INTO actual FROM support_actions WHERE id=NEW.action_id FOR UPDATE;
        IF actual.status<>'awaiting_approval' OR NEW.revision<>actual.revision
           OR NEW.retrieval_run_id<>actual.retrieval_run_id
           OR NEW.text_hash<>encode(sha256(convert_to(actual.text,'UTF8')),'hex')
           OR NOT EXISTS(SELECT FROM users WHERE id=NEW.actor_id AND is_active AND role IN ('support','admin'))
        THEN RAISE EXCEPTION 'invalid human decision'; END IF;
      END IF;
      RETURN NEW;
    END $$""")
    for table in ("support_actions", "approvals"):
        op.execute(
            f"CREATE TRIGGER support_insert BEFORE INSERT ON {table} FOR EACH ROW EXECUTE FUNCTION support_insert_guard()"
        )


def downgrade() -> None:
    op.drop_table("approvals")
    op.drop_table("support_actions")
    op.execute("DROP FUNCTION protect_support_action()")
    op.execute("DROP FUNCTION support_insert_guard()")
    op.drop_constraint("ticket_mock_order", "support_tickets", type_="foreignkey")
    op.drop_table("mock_orders")
