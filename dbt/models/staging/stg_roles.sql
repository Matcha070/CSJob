select role_id, name as role_name, role_group, depth
from {{ source('pipeline', 'roles') }}
