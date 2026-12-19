-- One row per role x level x skill x quarter.
select role_id, seniority, skill_id, quarter, count(*)
from {{ ref('mart_role_skill_quarter') }}
group by role_id, seniority, skill_id, quarter
having count(*) > 1
