-- One row per tech posting with only the fields the dashboard shows (no description text).
select
    posting_id, title, url, company_name, source_system, language,
    role_id, role_name, role_group, seniority,
    work_mode, english_required, years_exp_min, salary_mid_thb,
    first_seen, last_seen, is_open, quarter, quarter_start
from {{ ref('int_tech_postings') }}
