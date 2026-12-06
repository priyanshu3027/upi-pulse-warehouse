with files as (

    {{ latest_file_versions(source('phonepe_pulse', 'aggregated_transaction')) }}

),

-- payload.data.transactionData is an array with one element per payment
-- category; each holds a paymentInstruments array with a single TOTAL entry.
flattened as (

    select
        files.state_slug,
        files.calendar_year,
        files.calendar_quarter,
        files._source_file,
        files._loaded_at,
        category.value:name::varchar as payment_category_code,
        instrument.value:count::number(38, 0) as transaction_count,
        to_timestamp_ntz(files.payload:responseTimestamp::number, 3) as source_generated_at
    from files,
        lateral flatten(input => files.payload:data:transactionData) as category,
        lateral flatten(input => category.value:paymentInstruments) as instrument
    where instrument.value:type::varchar = 'TOTAL'

)

select
    state_slug,
    calendar_year,
    calendar_quarter,
    {{ quarter_key('calendar_year', 'calendar_quarter') }} as quarter_key,
    payment_category_code,
    transaction_count,
    source_generated_at,
    _source_file,
    _loaded_at
from flattened
