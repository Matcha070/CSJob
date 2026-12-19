select company_id, name as company_name, source_system, industry
from {{ source('pipeline', 'companies') }}
