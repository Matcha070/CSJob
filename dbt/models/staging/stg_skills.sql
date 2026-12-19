select skill_id, canonical_name as skill_name, category as skill_category
from {{ source('pipeline', 'skills') }}
where active
