-- Every state publishes a transaction file for every quarter. A state missing
-- from a quarter that other states have means a file failed to land or load,
-- and national totals for that quarter would be understated without any error.

with loaded as (

    select distinct
        state_slug,
        quarter_key
    from {{ ref('stg_phonepe__district_transactions') }}

),

loaded_quarters as (

    select distinct quarter_key
    from loaded

),

expected as (

    select
        states.state_slug,
        loaded_quarters.quarter_key
    from {{ ref('india_states') }} as states
    cross join loaded_quarters

)

select
    expected.state_slug,
    expected.quarter_key
from expected
left join loaded
    on
        expected.state_slug = loaded.state_slug
        and expected.quarter_key = loaded.quarter_key
where loaded.state_slug is null
