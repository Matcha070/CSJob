-- Skill x role over all quarters (FR-4.3): share of each role's postings asking for the skill,
-- and how many roles ask for it in at least 20% of their postings.
with role_totals as (
    select role_id, role_name, role_group, count(*) as posting_count
    from {{ ref('int_tech_postings') }}
    group by role_id, role_name, role_group
),

skill_role as (
    select role_id, skill_id, skill_name, skill_category, count(distinct posting_id) as skill_count
    from {{ ref('int_tech_posting_skills') }}
    group by role_id, skill_id, skill_name, skill_category
),

joined as (
    select
        s.skill_name,
        s.skill_category,
        r.role_id,
        r.role_name,
        r.role_group,
        s.skill_count,
        r.posting_count,
        s.skill_count::numeric / r.posting_count as skill_share
    from skill_role as s
    join role_totals as r on r.role_id = s.role_id
)

select
    *,
    count(*) filter (where skill_share >= 0.2) over (partition by skill_name) as roles_ge_20pct
from joined
