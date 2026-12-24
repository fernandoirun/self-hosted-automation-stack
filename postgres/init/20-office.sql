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

-- The order of the steps is a rule of the database, not a habit of the workflow. Whatever the workflow
-- does, an enquiry cannot be sent without having been approved, and it cannot be sent twice.
CREATE FUNCTION check_step() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status = OLD.status AND NEW.status = 'waiting' THEN
    RETURN NEW;
  END IF;
  IF (OLD.status, NEW.status) NOT IN (
    ('waiting', 'approved'), ('waiting', 'rejected'), ('waiting', 'expired'),
    ('approved', 'sending'), ('sending', 'sent')
  ) THEN
    RAISE EXCEPTION 'an enquiry cannot go from % to %', OLD.status, NEW.status;
  END IF;
  IF NEW.email <> OLD.email THEN
    RAISE EXCEPTION 'the address of an enquiry does not change';
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER enquiries_step BEFORE UPDATE ON enquiries FOR EACH ROW EXECUTE FUNCTION check_step();

CREATE TABLE backups (
  finished_at timestamptz PRIMARY KEY DEFAULT now(),
  bytes       bigint NOT NULL
);

-- The workflow writes enquiries. It cannot delete them, and it cannot see anything else.
GRANT SELECT, INSERT, UPDATE ON enquiries TO office;

-- The panels count things. They never see a name, an address or a message.
CREATE VIEW enquiry_numbers AS
  SELECT received_at, category, language, draft_source, draft_reasons, status, decided_at, sent_at,
         cardinality(flags) > 0 AS flagged
  FROM enquiries;
GRANT SELECT ON enquiry_numbers, backups TO reader;
