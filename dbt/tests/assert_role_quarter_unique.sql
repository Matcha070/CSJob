select role_id, seniority, quarter, count(*)
from {{ ref('mart_role_quarter') }}
group by role_id, seniority, quarter
having count(*) > 1
