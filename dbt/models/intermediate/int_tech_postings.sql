-- Tech postings only: role known and not `not_tech`. This is the base every mart counts from.
-- seniority stays 'unknown' when neither the title nor the LLM gave a level.
select
    p.posting_id,
    p.title,
    p.url,
    c.company_name,
    p.source_system,
    p.language,
    p.role_id,
    r.role_name,
    r.role_group,
    coalesce(p.seniority, 'unknown') as seniority,
    p.work_mode,
    p.english_required,
    p.years_exp_min,
    p.salary_min_thb,
    p.salary_max_thb,
    -- one number per posting for salary stats: midpoint of the stated range, or the one bound given
    case
        when p.salary_min_thb is not null and p.salary_max_thb is not null
            then (p.salary_min_thb + p.salary_max_thb) / 2
        else coalesce(p.salary_min_thb, p.salary_max_thb)
    end as salary_mid_thb,
    p.first_seen,
    p.last_seen,
    p.is_open,
    p.quarter_start,
    p.quarter
from {{ ref('stg_postings') }} as p
join {{ ref('stg_roles') }} as r on r.role_id = p.role_id
join {{ ref('stg_companies') }} as c on c.company_id = p.company_id
where r.role_group <> 'not_tech'
