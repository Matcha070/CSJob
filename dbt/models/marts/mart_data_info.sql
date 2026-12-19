-- One row for the dashboard's "data as of" bar and About page.
with last_run as (
    select finished_at, status
    from {{ ref('stg_pipeline_runs') }}
    where finished_at is not null
    order by finished_at desc
    limit 1
)

select
    (select finished_at from last_run) as last_run_at,
    (select status from last_run) as last_run_status,
    count(*) as tech_posting_count,
    count(*) filter (where is_open) as open_tech_posting_count,
    count(distinct company_name) as company_count,
    min(first_seen) as first_seen_min,
    max(first_seen) as first_seen_max,
    min(quarter) as first_quarter,
    max(quarter) as last_quarter,
    count(salary_mid_thb) as salary_posting_count
from {{ ref('int_tech_postings') }}
