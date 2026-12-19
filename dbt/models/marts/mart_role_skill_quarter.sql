-- Role x level x skill x quarter (FR-4.1): how many postings ask for each skill,
-- its share of the role's postings, and the change against the previous quarter.
with denom as (
    select role_id, seniority, quarter_start, posting_count
    from {{ ref('mart_role_quarter') }}
),

skill_counts as (
    select
        role_id, role_group, seniority, quarter, quarter_start,
        skill_id, skill_name, skill_category,
        count(*) as skill_count,
        count(*) filter (where requirement = 'must') as must_count,
        count(*) filter (where requirement = 'nice') as nice_count
    from {{ ref('int_tech_posting_skills') }}
    group by role_id, role_group, seniority, quarter, quarter_start, skill_id, skill_name, skill_category
)

select
    s.role_id,
    s.role_group,
    s.seniority,
    s.quarter,
    s.quarter_start,
    s.skill_id,
    s.skill_name,
    s.skill_category,
    s.skill_count,
    s.must_count,
    s.nice_count,
    d.posting_count,
    s.skill_count::numeric / d.posting_count as skill_share,
    pd.posting_count as prev_posting_count,
    case when pd.posting_count is not null
        then coalesce(ps.skill_count, 0)::numeric / pd.posting_count
    end as prev_skill_share,
    case when pd.posting_count is not null
        then s.skill_count::numeric / d.posting_count
            - coalesce(ps.skill_count, 0)::numeric / pd.posting_count
    end as share_change
from skill_counts as s
join denom as d
    on d.role_id = s.role_id and d.seniority = s.seniority and d.quarter_start = s.quarter_start
left join denom as pd
    on pd.role_id = s.role_id and pd.seniority = s.seniority
    and pd.quarter_start = (s.quarter_start - interval '3 months')::date
left join skill_counts as ps
    on ps.role_id = s.role_id and ps.seniority = s.seniority and ps.skill_id = s.skill_id
    and ps.quarter_start = (s.quarter_start - interval '3 months')::date
