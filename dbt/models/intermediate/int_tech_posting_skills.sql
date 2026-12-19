select
    t.posting_id,
    t.role_id,
    t.role_group,
    t.seniority,
    t.quarter,
    t.quarter_start,
    s.skill_id,
    s.skill_name,
    s.skill_category,
    ps.requirement
from {{ ref('int_tech_postings') }} as t
join {{ ref('stg_posting_skills') }} as ps on ps.posting_id = t.posting_id
join {{ ref('stg_skills') }} as s on s.skill_id = ps.skill_id
