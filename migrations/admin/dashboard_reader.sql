-- One-time setup on Supabase, run by the project admin (SQL editor), not by the pipeline.
-- The pipeline role cannot create schemas or roles, so dbt's schemas and the dashboard's
-- read-only role are made here. Safe to run again.
--
-- After this, set the reader's password yourself (never commit it):
--   ALTER ROLE dashboard_reader LOGIN PASSWORD '<new password>';
-- The dashboard then connects with the Session pooler URL as user dashboard_reader.<project ref>.

CREATE SCHEMA IF NOT EXISTS mart;
CREATE SCHEMA IF NOT EXISTS dbt_staging;
GRANT USAGE, CREATE ON SCHEMA mart TO jobmarket_pipeline;
GRANT USAGE, CREATE ON SCHEMA dbt_staging TO jobmarket_pipeline;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dashboard_reader') THEN
        CREATE ROLE dashboard_reader NOLOGIN;
    END IF;
END $$;

-- The reader sees schema mart only: no raw, clean or staging data, and no writes.
GRANT USAGE ON SCHEMA mart TO dashboard_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA mart TO dashboard_reader;
-- dbt rebuilds mart tables every run; new tables made by the pipeline role stay readable.
ALTER DEFAULT PRIVILEGES FOR ROLE jobmarket_pipeline IN SCHEMA mart
    GRANT SELECT ON TABLES TO dashboard_reader;
ALTER ROLE dashboard_reader SET default_transaction_read_only = on;
