with files as (

    {{ latest_file_versions(source('phonepe_pulse', 'map_merchant')) }}

),

-- Same shape as the user files: payload.data.hoverData is an object keyed by
-- district name.
flattened as (

    select
        files.state_slug,
        files.calendar_year,
        files.calendar_quarter,
        files._source_file,
        files._loaded_at,
        district.key as source_district_name,
        district.value:registeredCount::number(38, 0) as registered_merchants
    from files,
        lateral flatten(input => files.payload:data:hoverData) as district

)

select
    state_slug,
    {{ clean_district_name('source_district_name') }} as district_name,
    calendar_year,
    calendar_quarter,
    {{ quarter_key('calendar_year', 'calendar_quarter') }} as quarter_key,
    registered_merchants,
    _source_file,
    _loaded_at
from flattened
