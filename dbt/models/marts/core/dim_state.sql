with states as (

    select * from {{ ref('india_states') }}

)

select
    {{ dbt_utils.generate_surrogate_key(['state_slug']) }} as state_key,
    state_slug,
    state_name,
    state_type,
    region
from states
