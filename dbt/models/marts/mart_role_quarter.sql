-- Role x level x quarter: posting counts and the shares the role page shows.
-- Counts (not percentages) so the dashboard can add up any mix of levels or roles.
select
    role_id,
    role_name,
    role_group,
    seniority,
    quarter,
    quarter_start,
    count(*) as posting_count,
    count(*) filter (where is_open) as open_count,
    count(*) filter (where english_required) as english_required_count,
    count(english_required) as english_known_count,
    count(*) filter (where work_mode = 'onsite') as onsite_count,
    count(*) filter (where work_mode = 'hybrid') as hybrid_count,
    count(*) filter (where work_mode = 'remote') as remote_count,
    count(work_mode) as work_mode_known_count,
    count(salary_mid_thb) as salary_count
from {{ ref('int_tech_postings') }}
group by role_id, role_name, role_group, seniority, quarter, quarter_start
