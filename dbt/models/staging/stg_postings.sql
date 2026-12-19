-- One row per unique posting (duplicates merged by the cleaner are dropped).
-- Quarter follows the project rule: the Bangkok-time quarter of first_seen.
select
    p.posting_id,
    p.company_id,
    p.source_system,
    p.title,
    p.url,
    p.language,
    p.role_id,
    p.seniority,
    p.work_mode,
    p.english_required,
    p.years_exp_min,
    p.salary_min_thb,
    p.salary_max_thb,
    p.is_remote,
    p.first_seen,
    p.last_seen,
    p.is_open,
    date_trunc('quarter', p.first_seen at time zone 'Asia/Bangkok')::date as quarter_start,
    to_char(p.first_seen at time zone 'Asia/Bangkok', 'YYYY-"Q"Q') as quarter
from {{ source('pipeline', 'postings') }} as p
where p.duplicate_of is null
