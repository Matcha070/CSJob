-- Role x level x quarter salary range (FR-4.2), plus seniority = 'all' rows per role.
-- p25 / median / p75 stay NULL until at least var('min_salary_postings') postings state a salary.
with grouped as (
    select
        role_id,
        coalesce(seniority, 'all') as seniority,
        quarter,
        count(*) as posting_count,
        count(salary_mid_thb) as n_with_salary,
        percentile_cont(0.25) within group (order by salary_mid_thb) as p25,
        percentile_cont(0.5) within group (order by salary_mid_thb) as median,
        percentile_cont(0.75) within group (order by salary_mid_thb) as p75
    from {{ ref('int_tech_postings') }}
    group by grouping sets ((role_id, seniority, quarter), (role_id, quarter))
)

select
    role_id,
    seniority,
    quarter,
    posting_count,
    n_with_salary,
    case when n_with_salary >= {{ var('min_salary_postings') }} then round(p25::numeric, 0) end as p25_thb,
    case when n_with_salary >= {{ var('min_salary_postings') }} then round(median::numeric, 0) end as median_thb,
    case when n_with_salary >= {{ var('min_salary_postings') }} then round(p75::numeric, 0) end as p75_thb
from grouped
