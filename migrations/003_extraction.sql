-- M2 schema: role and skill dictionaries, extracted fields, extraction log, candidate queue.
-- roles / skills are synced from config/roles.yaml and config/skills.yaml (db.sync_dictionaries).

CREATE TABLE IF NOT EXISTS roles (
    role_id     text PRIMARY KEY,          -- e.g. data_analyst, not_tech
    name        text NOT NULL,
    role_group  text NOT NULL,             -- data_ai | network_security | software_dev | iot | other | not_tech
    depth       text NOT NULL              -- fine | coarse
);

CREATE TABLE IF NOT EXISTS skills (
    skill_id        serial PRIMARY KEY,
    canonical_name  text NOT NULL UNIQUE,
    category        text NOT NULL,
    aliases         text[] NOT NULL DEFAULT '{}',
    active          boolean NOT NULL DEFAULT true   -- false when removed from skills.yaml
);

ALTER TABLE postings
    ADD COLUMN IF NOT EXISTS role_id          text REFERENCES roles (role_id),
    ADD COLUMN IF NOT EXISTS role_method      text,           -- rule | llm
    ADD COLUMN IF NOT EXISTS seniority        text,           -- intern | entry | mid | senior
    ADD COLUMN IF NOT EXISTS work_mode        text,           -- onsite | hybrid | remote; NULL if not stated
    ADD COLUMN IF NOT EXISTS english_required boolean,        -- NULL if not stated
    ADD COLUMN IF NOT EXISTS years_exp_min    numeric(4, 1),  -- NULL if not stated
    ADD COLUMN IF NOT EXISTS extracted_hash   text;           -- content_hash of the last finished extraction
CREATE INDEX IF NOT EXISTS postings_role_idx ON postings (role_id, seniority);

-- One skill in one posting (PRD 7).
CREATE TABLE IF NOT EXISTS posting_skills (
    posting_id   bigint NOT NULL REFERENCES postings (posting_id) ON DELETE CASCADE,
    skill_id     integer NOT NULL REFERENCES skills (skill_id),
    requirement  text NOT NULL DEFAULT 'unknown',  -- must | nice | unknown
    method       text NOT NULL,                    -- dictionary | llm
    PRIMARY KEY (posting_id, skill_id)
);
CREATE INDEX IF NOT EXISTS posting_skills_skill_idx ON posting_skills (skill_id);

-- One extraction attempt for one posting. Every LLM result keeps model + prompt_version.
CREATE TABLE IF NOT EXISTS extraction_runs (
    extraction_id   bigserial PRIMARY KEY,
    posting_id      bigint NOT NULL REFERENCES postings (posting_id) ON DELETE CASCADE,
    run_id          integer REFERENCES pipeline_runs (run_id),
    content_hash    text NOT NULL,
    method          text NOT NULL,              -- rules | llm
    model           text,                       -- NULL for rules-only
    prompt_version  text,
    status          text NOT NULL,              -- ok | review (schema failed twice) | error
    input_tokens    integer NOT NULL DEFAULT 0,
    output_tokens   integer NOT NULL DEFAULT 0,
    cost_usd        numeric(10, 6) NOT NULL DEFAULT 0,
    result          jsonb,
    error           text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS extraction_runs_posting_idx ON extraction_runs (posting_id, created_at);
CREATE INDEX IF NOT EXISTS extraction_runs_status_idx ON extraction_runs (status);

-- Skills the LLM found that the dictionary does not know (FR-3.7). Approve via
-- scripts/review_candidates.py; nothing goes into skills.yaml without a person deciding.
CREATE TABLE IF NOT EXISTS skill_candidates (
    candidate_id        serial PRIMARY KEY,
    raw_text            text NOT NULL,
    normalized          text NOT NULL UNIQUE,       -- lower-case, single spaces
    seen_count          integer NOT NULL DEFAULT 1,
    example_posting_id  bigint REFERENCES postings (posting_id) ON DELETE SET NULL,
    first_seen          timestamptz NOT NULL DEFAULT now(),
    last_seen           timestamptz NOT NULL DEFAULT now(),
    status              text NOT NULL DEFAULT 'pending',  -- pending | approved | mapped | rejected
    mapped_skill_id     integer REFERENCES skills (skill_id),
    decided_at          timestamptz
);

ALTER TABLE roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE posting_skills ENABLE ROW LEVEL SECURITY;
ALTER TABLE extraction_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE skill_candidates ENABLE ROW LEVEL SECURITY;
