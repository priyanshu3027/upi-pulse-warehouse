with files as (

    {{ latest_file_versions(source('phonepe_pulse', 'map_transaction')) }}

),

-- payload.data.hoverDataList is an array with one element per district; each
-- holds a metric array with a single TOTAL entry (count and amount in rupees).
flattened as (

    select
        files.state_slug,
        files.calendar_year,
        files.calendar_quarter,
        files._source_file,
        files._loaded_at,
        district.value:name::varchar as source_district_name,
        district_metric.value:count::number(38, 0) as transaction_count,
        district_metric.value:amount::number(38, 2) as transaction_amount_inr
    from files,
        lateral flatten(input => files.payload:data:hoverDataList) as district,
        lateral flatten(input => district.value:metric) as district_metric
    where district_metric.value:type::varchar = 'TOTAL'

)

select
    state_slug,
    {{ clean_district_name('source_district_name') }} as district_name,
    calendar_year,
    calendar_quarter,
    {{ quarter_key('calendar_year', 'calendar_quarter') }} as quarter_key,
    transaction_count,
    transaction_amount_inr,
    _source_file,
    _loaded_at
from flattened
