-- Skills that appear in the same posting (FR-4.3), per role group and for the whole market
-- (role_group = 'all'). Pairs seen in fewer than 2 postings are dropped.
with posting_skill as (
    select distinct posting_id, role_group, skill_id, skill_name
    from {{ ref('int_tech_posting_skills') }}
),

scoped as (
    select posting_id, role_group, skill_id, skill_name from posting_skill
    union all
    select posting_id, 'all' as role_group, skill_id, skill_name from posting_skill
),

skill_totals as (
    select role_group, skill_id, count(*) as skill_count
    from scoped
    group by role_group, skill_id
),

group_totals as (
    select role_group, count(distinct posting_id) as posting_count
    from scoped
    group by role_group
),

pairs as (
    select
        a.role_group,
        a.skill_id as skill_a_id,
        a.skill_name as skill_a,
        b.skill_id as skill_b_id,
        b.skill_name as skill_b,
        count(*) as pair_count
    from scoped as a
    join scoped as b
        on b.posting_id = a.posting_id and b.role_group = a.role_group and b.skill_id > a.skill_id
    group by a.role_group, a.skill_id, a.skill_name, b.skill_id, b.skill_name
    having count(*) >= 2
)

select
    p.role_group,
    p.skill_a,
    p.skill_b,
    p.pair_count,
    ta.skill_count as skill_a_count,
    tb.skill_count as skill_b_count,
    g.posting_count,
    p.pair_count::numeric / (ta.skill_count + tb.skill_count - p.pair_count) as jaccard
from pairs as p
join skill_totals as ta on ta.role_group = p.role_group and ta.skill_id = p.skill_a_id
join skill_totals as tb on tb.role_group = p.role_group and tb.skill_id = p.skill_b_id
join group_totals as g on g.role_group = p.role_group
