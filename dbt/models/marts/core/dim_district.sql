-- A district is identified by its state and its name as published. District
-- boundaries change (new districts are carved out, others are renamed), so the
-- first and last quarter a district was reported are kept alongside it.

with activity as (

    select * from {{ ref('int_district_quarterly_activity') }}

),

states as (

    select * from {{ ref('dim_state') }}

),

districts as (

    select
        state_slug,
        district_name,
        min(quarter_key) as first_reported_quarter_key,
        max(quarter_key) as last_reported_quarter_key
    from activity
    group by
        state_slug,
        district_name

)

select
    {{ dbt_utils.generate_surrogate_key(['districts.state_slug', 'districts.district_name']) }} as district_key,
    states.state_key,
    districts.district_name,
    states.state_name,
    states.region,
    districts.first_reported_quarter_key,
    districts.last_reported_quarter_key
from districts
inner join states
    on districts.state_slug = states.state_slug
