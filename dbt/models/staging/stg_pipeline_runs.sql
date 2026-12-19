select run_id, started_at, finished_at, status, open_postings, new_postings, closed_postings
from {{ source('pipeline', 'pipeline_runs') }}
