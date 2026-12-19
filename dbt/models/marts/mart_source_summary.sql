-- Where tech postings come from, for the About page.
select
    source_system,
    count(distinct company_name) as company_count,
    count(*) as tech_posting_count
from {{ ref('int_tech_postings') }}
group by source_system
