-- The same transactions are published twice: split by district (map files)
-- and split by payment category (aggregated files). For every state and
-- quarter the two splits must add up to the same number. A difference means a
-- file is missing or stale on one side, or one of the flattening models has
-- dropped or duplicated rows.

with by_district as (

    select
        state_slug,
        quarter_key,
        sum(transaction_count) as transaction_count
    from {{ ref('stg_phonepe__district_transactions') }}
    group by
        state_slug,
        quarter_key

),

by_category as (

    select
        state_slug,
        quarter_key,
        sum(transaction_count) as transaction_count
    from {{ ref('stg_phonepe__state_category_transactions') }}
    group by
        state_slug,
        quarter_key

)

select
    coalesce(by_district.state_slug, by_category.state_slug) as state_slug,
    coalesce(by_district.quarter_key, by_category.quarter_key) as quarter_key,
    by_district.transaction_count as district_total,
    by_category.transaction_count as category_total
from by_district
full outer join by_category
    on
        by_district.state_slug = by_category.state_slug
        and by_district.quarter_key = by_category.quarter_key
where by_district.transaction_count is distinct from by_category.transaction_count
