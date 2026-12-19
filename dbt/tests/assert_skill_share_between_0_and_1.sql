select *
from {{ ref('mart_role_skill_quarter') }}
where skill_share < 0 or skill_share > 1 or skill_count > posting_count
