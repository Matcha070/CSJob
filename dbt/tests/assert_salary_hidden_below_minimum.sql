-- PRD: no salary figure when fewer than 10 postings state a salary.
select *
from {{ ref('mart_role_salary_quarter') }}
where n_with_salary < {{ var('min_salary_postings') }}
  and (p25_thb is not null or median_thb is not null or p75_thb is not null)
