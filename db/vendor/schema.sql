-- PostgreSQL 17 schema-only export after 012. For an empty vendor store.
CREATE SCHEMA otterpost;

CREATE FUNCTION otterpost.next_poll(instant timestamp with time zone) RETURNS timestamp with time zone
    LANGUAGE sql IMMUTABLE
    RETURN (date_bin('00:05:00'::interval, instant, '2000-01-01 00:00:00+00'::timestamp with time zone) + '00:05:00'::interval);

CREATE FUNCTION otterpost.publish_change() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'otterpost', 'pg_temp'
    AS $$
DECLARE
    workspace uuid;
    recipient uuid;
    investigation uuid;
    entry bigint;
BEGIN
    -- A workspace clock tick has no timeline body and is visible to everyone.
    IF TG_TABLE_NAME = 'timeline' THEN
        workspace := NEW.workspace_id;
        investigation := NEW.case_id;
        entry := NEW.sequence;
        IF NEW.audience = 'shared' THEN
            SELECT s.customer_id INTO recipient FROM cases c JOIN shipments s
              ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
              WHERE c.workspace_id=NEW.workspace_id AND c.id=investigation;
        END IF;
    ELSE
        workspace := NEW.id;
    END IF;

    WITH advanced AS (
        INSERT INTO stream_heads (workspace_id, account_id, position)
        SELECT workspace_id,id,1 FROM accounts
        WHERE workspace_id=workspace
          AND (investigation IS NULL OR role='operator' OR id=recipient)
        ORDER BY role DESC,id
        ON CONFLICT (workspace_id,account_id) DO UPDATE SET position=stream_heads.position+1
        RETURNING workspace_id,account_id,position
    )
    INSERT INTO stream_events (workspace_id,account_id,position,case_id,sequence)
    SELECT workspace_id,account_id,position,investigation,entry FROM advanced;
    RETURN NEW;
END
$$;

CREATE FUNCTION otterpost.start_tracking() RETURNS trigger
    LANGUAGE plpgsql
    SET search_path TO 'otterpost', 'pg_temp'
    AS $$
BEGIN
    INSERT INTO tracking (workspace_id,shipment_id,next_poll_at)
    SELECT NEW.workspace_id,NEW.id,next_poll(clock_at) FROM workspaces WHERE id=NEW.workspace_id;
    RETURN NEW;
END
$$;

SET default_tablespace = '';

SET default_table_access_method = heap;

CREATE TABLE otterpost.access_tokens (
    token_hash bytea NOT NULL,
    workspace_id uuid NOT NULL,
    account_id uuid NOT NULL,
    expires_at timestamp with time zone NOT NULL
);

CREATE TABLE otterpost.accounts (
    workspace_id uuid NOT NULL,
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    username text NOT NULL,
    password_hash text NOT NULL,
    display_name text NOT NULL,
    role text NOT NULL,
    permissions text[] DEFAULT '{}'::text[] NOT NULL,
    suspended boolean DEFAULT false NOT NULL,
    CONSTRAINT accounts_role_check CHECK ((role = ANY (ARRAY['customer'::text, 'operator'::text, 'service'::text])))
);

CREATE TABLE otterpost.bookings (
    id uuid NOT NULL,
    workspace_id uuid NOT NULL,
    case_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    slot text NOT NULL,
    approval_id uuid,
    status text NOT NULL,
    automated boolean NOT NULL,
    assignment bigint NOT NULL,
    confirmation uuid,
    due_at timestamp with time zone NOT NULL
);

CREATE TABLE otterpost.cases (
    workspace_id uuid NOT NULL,
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    shipment_id uuid NOT NULL,
    issue text NOT NULL,
    resolved_at timestamp with time zone,
    sms_consent boolean DEFAULT false NOT NULL,
    last_sequence bigint DEFAULT 0 NOT NULL,
    control_version bigint DEFAULT 1 NOT NULL,
    owner text DEFAULT 'operator'::text NOT NULL,
    review_reason text,
    assignment bigint DEFAULT 1 NOT NULL,
    consent_id uuid,
    assigned_at timestamp with time zone,
    dispute_open boolean DEFAULT false NOT NULL,
    dispute_resolved_at timestamp with time zone,
    sms_enrollment text DEFAULT 'simulated'::text NOT NULL,
    CONSTRAINT cases_check CHECK (((NOT dispute_open) OR ((owner = 'operator'::text) AND (resolved_at IS NULL) AND (dispute_resolved_at IS NULL) AND (NOT sms_consent)))),
    CONSTRAINT cases_check1 CHECK (((dispute_resolved_at IS NULL) OR (resolved_at IS NOT NULL))),
    CONSTRAINT cases_review_reason_check CHECK ((review_reason = ANY (ARRAY['access'::text, 'conflict'::text])))
);

CREATE TABLE otterpost.commitments (
    workspace_id uuid NOT NULL,
    case_id uuid,
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    due_at timestamp with time zone NOT NULL,
    purpose text NOT NULL,
    status text NOT NULL,
    fired_at timestamp with time zone,
    generation bigint DEFAULT 1 NOT NULL,
    evidence_id uuid,
    reason text,
    operation_id uuid,
    CONSTRAINT commitments_purpose_check CHECK ((purpose = 'delay_sms'::text)),
    CONSTRAINT commitments_status_check CHECK ((status = ANY (ARRAY['scheduled'::text, 'queued'::text, 'sent'::text, 'cancelled'::text])))
);

CREATE TABLE otterpost.courier_receipts (
    id uuid NOT NULL,
    confirmation uuid DEFAULT gen_random_uuid() NOT NULL,
    slot text NOT NULL
);

CREATE TABLE otterpost.courier_scans (
    workspace_id uuid NOT NULL,
    source text NOT NULL,
    event_id uuid NOT NULL,
    case_id uuid NOT NULL,
    status text NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    received_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    outcome text NOT NULL,
    duplicates integer DEFAULT 0 NOT NULL,
    event_type text GENERATED ALWAYS AS (
CASE
    WHEN ((source = 'partner'::text) AND (outcome = 'applied'::text)) THEN 'tracking.changed'::text
    ELSE NULL::text
END) STORED,
    CONSTRAINT courier_scans_outcome_check CHECK ((outcome = ANY (ARRAY['applied'::text, 'stale'::text, 'unchanged'::text, 'conflict'::text])))
);

CREATE TABLE otterpost.deliveries (
    subscriber uuid NOT NULL,
    event_id uuid NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    retry_at timestamp with time zone DEFAULT now() NOT NULL,
    acknowledged_at timestamp with time zone
);

CREATE TABLE otterpost.events (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    case_id uuid NOT NULL,
    reference text NOT NULL,
    case_version bigint NOT NULL,
    assignment bigint NOT NULL,
    sequence bigint NOT NULL,
    event_type text NOT NULL,
    actor_kind text NOT NULL,
    actor_id uuid,
    causation_id uuid NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    payload jsonb DEFAULT '{}'::jsonb NOT NULL
);

CREATE TABLE otterpost.migrations (
    version integer NOT NULL,
    installed_at timestamp with time zone DEFAULT now()
);

CREATE TABLE otterpost.notes (
    id uuid NOT NULL,
    workspace_id uuid NOT NULL,
    case_id uuid NOT NULL,
    author uuid NOT NULL,
    subject uuid NOT NULL,
    scope text NOT NULL,
    visibility text NOT NULL,
    body text NOT NULL,
    verified boolean NOT NULL,
    evidence_id uuid,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone,
    supersedes uuid,
    CONSTRAINT notes_scope_check CHECK ((scope = ANY (ARRAY['case'::text, 'delivery'::text, 'customer'::text]))),
    CONSTRAINT notes_visibility_check CHECK ((visibility = ANY (ARRAY['internal'::text, 'staff'::text])))
);

CREATE TABLE otterpost.operations (
    workspace_id uuid NOT NULL,
    case_id uuid,
    request_id uuid NOT NULL,
    action text NOT NULL,
    received_at timestamp with time zone DEFAULT now() NOT NULL,
    actor_id uuid,
    receipt_id uuid DEFAULT gen_random_uuid() NOT NULL,
    content_hash bytea,
    result jsonb
);

CREATE TABLE otterpost.partner_feed (
    workspace_id uuid NOT NULL,
    shipment_id uuid NOT NULL,
    revision bigint DEFAULT 0 NOT NULL,
    scan jsonb,
    available_at timestamp with time zone,
    offline boolean DEFAULT false NOT NULL
);

CREATE TABLE otterpost.shipments (
    workspace_id uuid NOT NULL,
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    customer_id uuid NOT NULL,
    reference text NOT NULL,
    eta timestamp with time zone NOT NULL,
    delivered_at timestamp with time zone,
    scan_status text DEFAULT 'out_for_delivery'::text NOT NULL,
    scan_at timestamp with time zone,
    CONSTRAINT shipments_scan_status_check CHECK ((scan_status = ANY (ARRAY['out_for_delivery'::text, 'attempt_failed'::text, 'delivered'::text])))
);

CREATE TABLE otterpost.sms_inbound (
    workspace_id uuid NOT NULL,
    sid text NOT NULL,
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    customer_id uuid NOT NULL,
    enrollment_id text NOT NULL,
    simulated boolean NOT NULL,
    received_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    status text NOT NULL,
    case_id uuid,
    body text,
    CONSTRAINT sms_inbound_check CHECK (((status = 'pending'::text) = (body IS NOT NULL))),
    CONSTRAINT sms_inbound_check1 CHECK (((status = 'routed'::text) = (case_id IS NOT NULL))),
    CONSTRAINT sms_inbound_status_check CHECK ((status = ANY (ARRAY['ignored'::text, 'stopped'::text, 'pending'::text, 'routed'::text])))
);

CREATE TABLE otterpost.sms_optouts (
    workspace_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    simulated boolean NOT NULL,
    stopped_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL
);

CREATE TABLE otterpost.sms_outbox (
    workspace_id uuid NOT NULL,
    commitment_id uuid NOT NULL,
    body text NOT NULL,
    status text NOT NULL,
    simulated_receipt uuid,
    generation bigint DEFAULT 1 NOT NULL,
    operation_id uuid,
    origin_id uuid,
    automated boolean DEFAULT true NOT NULL,
    assignment bigint DEFAULT 1 NOT NULL,
    channel text DEFAULT 'simulated'::text NOT NULL,
    notification_id uuid DEFAULT gen_random_uuid() NOT NULL,
    provider_sid text,
    CONSTRAINT sms_outbox_channel_check CHECK ((channel = ANY (ARRAY['simulated'::text, 'twilio'::text]))),
    CONSTRAINT sms_outbox_check CHECK ((((channel = 'simulated'::text) AND (status = 'sent'::text)) = (simulated_receipt IS NOT NULL))),
    CONSTRAINT sms_outbox_check1 CHECK (((channel = 'twilio'::text) OR ((provider_sid IS NULL) AND (status = ANY (ARRAY['pending'::text, 'sent'::text, 'suppressed'::text]))))),
    CONSTRAINT sms_outbox_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'suppressed'::text, 'uncertain'::text, 'queued'::text, 'sent'::text, 'delivered'::text, 'failed'::text])))
);

CREATE TABLE otterpost.sms_segment_spend (
    arm_id uuid NOT NULL,
    notification_id uuid NOT NULL,
    billing_day date NOT NULL,
    segments integer NOT NULL,
    reserved_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL,
    CONSTRAINT sms_segment_spend_segments_check CHECK ((segments > 0))
);

CREATE TABLE otterpost.sms_status_events (
    notification_id uuid NOT NULL,
    status text NOT NULL,
    received_at timestamp with time zone DEFAULT clock_timestamp() NOT NULL
);

CREATE TABLE otterpost.stream_events (
    workspace_id uuid NOT NULL,
    account_id uuid NOT NULL,
    "position" bigint NOT NULL,
    case_id uuid,
    sequence bigint
);

CREATE TABLE otterpost.stream_heads (
    workspace_id uuid NOT NULL,
    account_id uuid NOT NULL,
    "position" bigint NOT NULL
);

CREATE TABLE otterpost.subscriptions (
    id uuid NOT NULL,
    workspace_id uuid NOT NULL,
    principal uuid NOT NULL,
    endpoint text NOT NULL,
    signing_key text NOT NULL,
    excluded text[] DEFAULT '{}'::text[] NOT NULL,
    CONSTRAINT subscriptions_signing_key_check CHECK ((length(signing_key) >= 32))
);

CREATE TABLE otterpost.tasks (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    workspace_id uuid NOT NULL,
    case_id uuid NOT NULL,
    kind text NOT NULL,
    status text NOT NULL,
    assignee uuid,
    finding text,
    slot text,
    expires_at timestamp with time zone NOT NULL,
    version bigint NOT NULL,
    decided_by uuid,
    external_reference text,
    escalated_at timestamp with time zone,
    CONSTRAINT tasks_check CHECK (((escalated_at IS NULL) OR ((kind = 'access'::text) AND (escalated_at >= expires_at))))
);

CREATE TABLE otterpost.timeline (
    workspace_id uuid NOT NULL,
    case_id uuid NOT NULL,
    sequence bigint NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    source text NOT NULL,
    audience text NOT NULL,
    body text NOT NULL,
    receipt_id uuid,
    origin_id uuid,
    CONSTRAINT timeline_audience_check CHECK ((audience = ANY (ARRAY['shared'::text, 'dispatch'::text])))
);

CREATE TABLE otterpost.tracking (
    workspace_id uuid NOT NULL,
    shipment_id uuid NOT NULL,
    last_cursor bigint DEFAULT 0 NOT NULL,
    next_poll_at timestamp with time zone NOT NULL,
    last_poll_at timestamp with time zone,
    poll_count bigint DEFAULT 0 NOT NULL,
    last_outcome text,
    claim_token uuid,
    lease_until timestamp with time zone,
    failures integer DEFAULT 0 NOT NULL,
    retry_at timestamp with time zone
);

CREATE TABLE otterpost.workspaces (
    id uuid NOT NULL,
    clock_at timestamp with time zone NOT NULL
);

ALTER TABLE ONLY otterpost.accounts
    ADD CONSTRAINT accounts_pkey PRIMARY KEY (workspace_id, id);

ALTER TABLE ONLY otterpost.accounts
    ADD CONSTRAINT accounts_username_key UNIQUE (username);

ALTER TABLE ONLY otterpost.bookings
    ADD CONSTRAINT bookings_pkey PRIMARY KEY (id);

ALTER TABLE ONLY otterpost.bookings
    ADD CONSTRAINT bookings_workspace_id_case_id_evidence_id_key UNIQUE (workspace_id, case_id, evidence_id);

ALTER TABLE ONLY otterpost.cases
    ADD CONSTRAINT cases_pkey PRIMARY KEY (workspace_id, id);

ALTER TABLE ONLY otterpost.commitments
    ADD CONSTRAINT commitments_pkey PRIMARY KEY (workspace_id, id);

ALTER TABLE ONLY otterpost.commitments
    ADD CONSTRAINT commitments_workspace_id_case_id_purpose_key UNIQUE (workspace_id, case_id, purpose);

ALTER TABLE ONLY otterpost.courier_receipts
    ADD CONSTRAINT courier_receipts_pkey PRIMARY KEY (id);

ALTER TABLE ONLY otterpost.courier_scans
    ADD CONSTRAINT courier_scans_pkey PRIMARY KEY (workspace_id, source, event_id);

ALTER TABLE ONLY otterpost.deliveries
    ADD CONSTRAINT deliveries_pkey PRIMARY KEY (subscriber, event_id);

ALTER TABLE ONLY otterpost.events
    ADD CONSTRAINT events_pkey PRIMARY KEY (id);

ALTER TABLE ONLY otterpost.migrations
    ADD CONSTRAINT migrations_pkey PRIMARY KEY (version);

ALTER TABLE ONLY otterpost.notes
    ADD CONSTRAINT notes_pkey PRIMARY KEY (id);

ALTER TABLE ONLY otterpost.notes
    ADD CONSTRAINT notes_supersedes_key UNIQUE (supersedes);

ALTER TABLE ONLY otterpost.partner_feed
    ADD CONSTRAINT partner_feed_pkey PRIMARY KEY (workspace_id, shipment_id);

ALTER TABLE ONLY otterpost.shipments
    ADD CONSTRAINT shipments_pkey PRIMARY KEY (workspace_id, id);

ALTER TABLE ONLY otterpost.shipments
    ADD CONSTRAINT shipments_workspace_id_reference_key UNIQUE (workspace_id, reference);

ALTER TABLE ONLY otterpost.sms_inbound
    ADD CONSTRAINT sms_inbound_pkey PRIMARY KEY (workspace_id, sid);

ALTER TABLE ONLY otterpost.sms_optouts
    ADD CONSTRAINT sms_optouts_pkey PRIMARY KEY (workspace_id, customer_id);

ALTER TABLE ONLY otterpost.sms_outbox
    ADD CONSTRAINT sms_outbox_notification_id_key UNIQUE (notification_id);

ALTER TABLE ONLY otterpost.sms_outbox
    ADD CONSTRAINT sms_outbox_pkey PRIMARY KEY (workspace_id, commitment_id, generation);

ALTER TABLE ONLY otterpost.sms_outbox
    ADD CONSTRAINT sms_outbox_provider_sid_key UNIQUE (provider_sid);

ALTER TABLE ONLY otterpost.sms_outbox
    ADD CONSTRAINT sms_outbox_simulated_receipt_key UNIQUE (simulated_receipt);

ALTER TABLE ONLY otterpost.sms_segment_spend
    ADD CONSTRAINT sms_segment_spend_notification_id_key UNIQUE (notification_id);

ALTER TABLE ONLY otterpost.sms_segment_spend
    ADD CONSTRAINT sms_segment_spend_pkey PRIMARY KEY (arm_id);

ALTER TABLE ONLY otterpost.sms_status_events
    ADD CONSTRAINT sms_status_events_pkey PRIMARY KEY (notification_id, status);

ALTER TABLE ONLY otterpost.stream_events
    ADD CONSTRAINT stream_events_pkey PRIMARY KEY (workspace_id, account_id, "position");

ALTER TABLE ONLY otterpost.stream_heads
    ADD CONSTRAINT stream_heads_pkey PRIMARY KEY (workspace_id, account_id);

ALTER TABLE ONLY otterpost.subscriptions
    ADD CONSTRAINT subscriptions_pkey PRIMARY KEY (id);

ALTER TABLE ONLY otterpost.tasks
    ADD CONSTRAINT tasks_pkey PRIMARY KEY (id);

ALTER TABLE ONLY otterpost.timeline
    ADD CONSTRAINT timeline_pkey PRIMARY KEY (workspace_id, case_id, sequence);

ALTER TABLE ONLY otterpost.tracking
    ADD CONSTRAINT tracking_pkey PRIMARY KEY (workspace_id, shipment_id);

ALTER TABLE ONLY otterpost.operations
    ADD CONSTRAINT web_requests_workspace_id_receipt_id_key UNIQUE (workspace_id, receipt_id);

ALTER TABLE ONLY otterpost.access_tokens
    ADD CONSTRAINT web_sessions_pkey PRIMARY KEY (token_hash);

ALTER TABLE ONLY otterpost.workspaces
    ADD CONSTRAINT workspaces_pkey PRIMARY KEY (id);

CREATE UNIQUE INDEX actor_request ON otterpost.operations USING btree (workspace_id, actor_id, request_id) NULLS NOT DISTINCT;

CREATE INDEX due_commitments ON otterpost.commitments USING btree (due_at) WHERE ((status = 'scheduled'::text) AND (fired_at IS NULL));

CREATE INDEX due_polls ON otterpost.tracking USING btree (next_poll_at);

CREATE UNIQUE INDEX one_batch_reply ON otterpost.timeline USING btree (workspace_id, case_id, origin_id) WHERE ((audience = 'shared'::text) AND (origin_id IS NOT NULL));

CREATE UNIQUE INDEX open_issue ON otterpost.cases USING btree (workspace_id, shipment_id, issue) WHERE (resolved_at IS NULL);

CREATE INDEX pending_deliveries ON otterpost.deliveries USING btree (retry_at) WHERE (acknowledged_at IS NULL);

CREATE INDEX pending_escalation ON otterpost.tasks USING btree (workspace_id, expires_at) WHERE ((kind = 'access'::text) AND (status = ANY (ARRAY['open'::text, 'claimed'::text])) AND (escalated_at IS NULL));

CREATE INDEX pending_sms ON otterpost.sms_inbound USING btree (workspace_id, customer_id, enrollment_id, received_at, id) WHERE (status = 'pending'::text);

CREATE UNIQUE INDEX pending_task ON otterpost.tasks USING btree (workspace_id, case_id) WHERE (status = ANY (ARRAY['open'::text, 'claimed'::text, 'approved'::text]));

CREATE INDEX sms_spend_day ON otterpost.sms_segment_spend USING btree (billing_day);

CREATE TRIGGER publish_clock AFTER UPDATE OF clock_at ON otterpost.workspaces FOR EACH ROW WHEN ((new.clock_at IS DISTINCT FROM old.clock_at)) EXECUTE FUNCTION otterpost.publish_change();

CREATE TRIGGER publish_entry AFTER INSERT ON otterpost.timeline FOR EACH ROW EXECUTE FUNCTION otterpost.publish_change();

CREATE TRIGGER track_shipment AFTER INSERT ON otterpost.shipments FOR EACH ROW EXECUTE FUNCTION otterpost.start_tracking();

ALTER TABLE ONLY otterpost.accounts
    ADD CONSTRAINT accounts_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES otterpost.workspaces(id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.bookings
    ADD CONSTRAINT bookings_approval_id_fkey FOREIGN KEY (approval_id) REFERENCES otterpost.tasks(id);

ALTER TABLE ONLY otterpost.bookings
    ADD CONSTRAINT bookings_evidence_id_fkey FOREIGN KEY (evidence_id) REFERENCES otterpost.tasks(id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.bookings
    ADD CONSTRAINT bookings_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.cases
    ADD CONSTRAINT cases_workspace_id_shipment_id_fkey FOREIGN KEY (workspace_id, shipment_id) REFERENCES otterpost.shipments(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.commitments
    ADD CONSTRAINT commitments_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.courier_scans
    ADD CONSTRAINT courier_scans_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.deliveries
    ADD CONSTRAINT deliveries_event_id_fkey FOREIGN KEY (event_id) REFERENCES otterpost.events(id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.deliveries
    ADD CONSTRAINT deliveries_subscriber_fkey FOREIGN KEY (subscriber) REFERENCES otterpost.subscriptions(id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.operations
    ADD CONSTRAINT demo_commands_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.events
    ADD CONSTRAINT events_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.notes
    ADD CONSTRAINT notes_supersedes_fkey FOREIGN KEY (supersedes) REFERENCES otterpost.notes(id);

ALTER TABLE ONLY otterpost.notes
    ADD CONSTRAINT notes_workspace_id_author_fkey FOREIGN KEY (workspace_id, author) REFERENCES otterpost.accounts(workspace_id, id);

ALTER TABLE ONLY otterpost.notes
    ADD CONSTRAINT notes_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.partner_feed
    ADD CONSTRAINT partner_feed_workspace_id_shipment_id_fkey FOREIGN KEY (workspace_id, shipment_id) REFERENCES otterpost.shipments(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.shipments
    ADD CONSTRAINT shipments_workspace_id_fkey FOREIGN KEY (workspace_id) REFERENCES otterpost.workspaces(id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.sms_outbox
    ADD CONSTRAINT sms_outbox_workspace_id_commitment_id_fkey FOREIGN KEY (workspace_id, commitment_id) REFERENCES otterpost.commitments(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.sms_status_events
    ADD CONSTRAINT sms_status_events_notification_id_fkey FOREIGN KEY (notification_id) REFERENCES otterpost.sms_outbox(notification_id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.stream_events
    ADD CONSTRAINT stream_events_workspace_id_account_id_fkey FOREIGN KEY (workspace_id, account_id) REFERENCES otterpost.stream_heads(workspace_id, account_id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.stream_events
    ADD CONSTRAINT stream_events_workspace_id_case_id_sequence_fkey FOREIGN KEY (workspace_id, case_id, sequence) REFERENCES otterpost.timeline(workspace_id, case_id, sequence) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.stream_heads
    ADD CONSTRAINT stream_heads_workspace_id_account_id_fkey FOREIGN KEY (workspace_id, account_id) REFERENCES otterpost.accounts(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.subscriptions
    ADD CONSTRAINT subscriptions_workspace_id_principal_fkey FOREIGN KEY (workspace_id, principal) REFERENCES otterpost.accounts(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.tasks
    ADD CONSTRAINT tasks_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.timeline
    ADD CONSTRAINT timeline_workspace_id_case_id_fkey FOREIGN KEY (workspace_id, case_id) REFERENCES otterpost.cases(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.timeline
    ADD CONSTRAINT timeline_workspace_id_receipt_id_fkey FOREIGN KEY (workspace_id, receipt_id) REFERENCES otterpost.operations(workspace_id, receipt_id);

ALTER TABLE ONLY otterpost.tracking
    ADD CONSTRAINT tracking_workspace_id_shipment_id_fkey FOREIGN KEY (workspace_id, shipment_id) REFERENCES otterpost.shipments(workspace_id, id) ON DELETE CASCADE;

ALTER TABLE ONLY otterpost.operations
    ADD CONSTRAINT web_requests_workspace_id_actor_id_fkey FOREIGN KEY (workspace_id, actor_id) REFERENCES otterpost.accounts(workspace_id, id);

ALTER TABLE ONLY otterpost.access_tokens
    ADD CONSTRAINT web_sessions_workspace_id_account_id_fkey FOREIGN KEY (workspace_id, account_id) REFERENCES otterpost.accounts(workspace_id, id) ON DELETE CASCADE;
