select posting_id, skill_id, requirement, method
from {{ source('pipeline', 'posting_skills') }}
