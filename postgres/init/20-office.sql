\connect office

CREATE TABLE enquiries (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  received_at   timestamptz NOT NULL DEFAULT now(),
  name          text NOT NULL,
  email         text NOT NULL,
  message       text NOT NULL,
  language      text NOT NULL,
  category      text NOT NULL,
  flags         text[] NOT NULL DEFAULT '{}',
  draft_source  text NOT NULL CHECK (draft_source IN ('template', 'model')),
  draft_reasons text[] NOT NULL DEFAULT '{}',
  subject       text NOT NULL,
  body          text NOT NULL,
  status        text NOT NULL DEFAULT 'waiting'
                CHECK (status IN ('waiting', 'approved', 'rejected', 'expired', 'sending', 'sent')),
  decided_at    timestamptz,
  sent_at       timestamptz
);

CREATE INDEX enquiries_open ON enquiries (received_at) WHERE status IN ('waiting', 'approved', 'sending');

CREATE TABLE backups (
  finished_at timestamptz PRIMARY KEY DEFAULT now(),
  bytes       bigint NOT NULL
);

-- The workflow never touches the table. It can only call the verbs below, and each one accepts an
-- enquiry in one state and leaves it in the next. Whatever anybody draws in n8n, an enquiry cannot
-- be sent without an approval, and it cannot be sent twice.
--
--   waiting ──► approved ──► sending ──► sent
--      ├──────► rejected
--      └──────► expired

CREATE FUNCTION add_enquiry(p jsonb) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
  INSERT INTO enquiries (name, email, message, language, category, flags, draft_source, subject, body)
  VALUES (p->>'name', p->>'email', p->>'message', p->>'language', p->>'category',
          ARRAY(SELECT jsonb_array_elements_text(p->'flags')), 'template',
          p#>>'{default_reply,subject}', p#>>'{default_reply,body}')
  RETURNING id
$$;

-- What came back from the model: either we use it, or we note why not and keep the template.
CREATE FUNCTION note_model_draft(p_id uuid, p jsonb) RETURNS TABLE (subject text, body text, draft_source text, draft_reasons text[])
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  RETURN QUERY
  UPDATE enquiries e SET
    subject       = CASE WHEN (p->>'allowed')::boolean THEN p->>'subject' ELSE e.subject END,
    body          = CASE WHEN (p->>'allowed')::boolean THEN p->>'body' ELSE e.body END,
    draft_source  = CASE WHEN (p->>'allowed')::boolean THEN 'model' ELSE 'template' END,
    draft_reasons = ARRAY(SELECT jsonb_array_elements_text(p->'reasons'))
  WHERE e.id = p_id AND e.status = 'waiting'
  RETURNING e.subject, e.body, e.draft_source, e.draft_reasons;
  IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not waiting', p_id; END IF;
END $$;

CREATE FUNCTION close_enquiry(p_id uuid, p_status text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF p_status NOT IN ('rejected', 'expired') THEN RAISE EXCEPTION 'cannot close an enquiry as %', p_status; END IF;
  UPDATE enquiries SET status = p_status, decided_at = now() WHERE id = p_id AND status = 'waiting';
  IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not waiting', p_id; END IF;
END $$;

CREATE FUNCTION approve_enquiry(p_id uuid, p_body text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  UPDATE enquiries SET status = 'approved', body = p_body, decided_at = now() WHERE id = p_id AND status = 'waiting';
  IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not waiting', p_id; END IF;
END $$;

-- Taking it out of the queue comes before sending. If the machine dies in between, the enquiry stays in
-- "sending" for a person to look at: better one reply missing than the same reply twice.
CREATE FUNCTION take_enquiry(p_id uuid) RETURNS TABLE (email text, subject text, body text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  RETURN QUERY
  UPDATE enquiries e SET status = 'sending' WHERE e.id = p_id AND e.status = 'approved'
  RETURNING e.email, e.subject, e.body;
  IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not approved', p_id; END IF;
END $$;

CREATE FUNCTION mark_sent(p_id uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  UPDATE enquiries SET status = 'sent', sent_at = now() WHERE id = p_id AND status = 'sending';
  IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not being sent', p_id; END IF;
END $$;

REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;
GRANT EXECUTE ON FUNCTION add_enquiry, note_model_draft, close_enquiry, approve_enquiry, take_enquiry, mark_sent TO office;

-- The panels count things. They never see a name, an address or a message.
CREATE VIEW enquiry_numbers AS
  SELECT received_at, category, language, draft_source, draft_reasons, status, decided_at, sent_at,
         cardinality(flags) > 0 AS flagged
  FROM enquiries;
GRANT SELECT ON enquiry_numbers, backups TO reader;
