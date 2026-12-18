-- M1 schema: config + raw + clean (postings) + ops. Later milestones add roles, skills, marts.

CREATE TABLE IF NOT EXISTS companies (
    company_id     serial PRIMARY KEY,
    name           text NOT NULL,
    source_system  text NOT NULL,  -- greenhouse | lever | ashby | smartrecruiters | workable_search | careers_page
    board_token    text,           -- NULL for workable_search companies
    industry       text,
    active         boolean NOT NULL DEFAULT true,
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_system, name)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id           serial PRIMARY KEY,
    started_at       timestamptz NOT NULL DEFAULT now(),
    finished_at      timestamptz,
    status           text NOT NULL DEFAULT 'running',  -- running | success | partial | failed
    sources_ok       integer NOT NULL DEFAULT 0,
    sources_failed   integer NOT NULL DEFAULT 0,
    fetched_postings integer NOT NULL DEFAULT 0,
    open_postings    integer NOT NULL DEFAULT 0,
    new_postings     integer NOT NULL DEFAULT 0,
    closed_postings  integer NOT NULL DEFAULT 0,
    errors           jsonb NOT NULL DEFAULT '[]'::jsonb,
    llm_cost_usd     numeric(10, 4) NOT NULL DEFAULT 0
);

-- One row per posting per fetch (FR-1.3). Kept as the source sent it.
CREATE TABLE IF NOT EXISTS raw_postings (
    raw_id         bigserial PRIMARY KEY,
    run_id         integer NOT NULL REFERENCES pipeline_runs (run_id),
    company_id     integer NOT NULL REFERENCES companies (company_id),
    source_system  text NOT NULL,
    source_job_id  text NOT NULL,
    fetched_at     timestamptz NOT NULL DEFAULT now(),
    payload        jsonb NOT NULL,
    UNIQUE (run_id, source_system, source_job_id)
);
CREATE INDEX IF NOT EXISTS raw_postings_job_idx ON raw_postings (source_system, source_job_id);

-- Clean layer: one row per posting after Thai filter and dedup.
-- No recruiter names/emails/phones here (cleaner strips them).
CREATE TABLE IF NOT EXISTS postings (
    posting_id        bigserial PRIMARY KEY,
    company_id        integer NOT NULL REFERENCES companies (company_id),
    source_system     text NOT NULL,
    source_job_id     text NOT NULL,
    title             text NOT NULL,
    location          text,
    url               text,
    description_text  text,
    content_hash      text NOT NULL,
    language          text,           -- th | en
    department        text,
    employment_type   text,
    seniority_hint    text,           -- level label from the source, if any
    is_remote         boolean NOT NULL DEFAULT false,
    posted_at         timestamptz,    -- from the source; NULL if not given
    salary_min_thb    numeric(12, 2), -- per month; NULL if not stated (never guessed)
    salary_max_thb    numeric(12, 2),
    salary_text       text,
    duplicate_of      bigint REFERENCES postings (posting_id),  -- FR-2.4
    first_seen        timestamptz NOT NULL,
    last_seen         timestamptz NOT NULL,
    is_open           boolean NOT NULL DEFAULT true,
    UNIQUE (source_system, company_id, source_job_id)
);
CREATE INDEX IF NOT EXISTS postings_open_idx ON postings (is_open);
CREATE INDEX IF NOT EXISTS postings_dedup_idx ON postings (company_id, lower(title));
