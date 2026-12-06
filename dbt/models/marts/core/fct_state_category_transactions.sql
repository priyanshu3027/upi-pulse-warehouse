{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='state_category_transaction_key',
        on_schema_change='fail'
    )
}}

-- Grain: one row per state, quarter and payment category.
--
-- Incremental: only files loaded since the last run are read. A new quarter
-- arrives as new rows; a quarter the source restated arrives as rows with the
-- same key and is merged over the old figures, so a run can be repeated
-- without creating duplicates.

with category_transactions as (

    select staged.*
    from {{ ref('stg_phonepe__state_category_transactions') }} as staged

    {% if is_incremental() %}
        where
            staged._loaded_at > (
                select coalesce(max(loaded._loaded_at), '1900-01-01'::timestamp_ltz)
                from {{ this }} as loaded
            )
    {% endif %}

)

select
    {{ dbt_utils.generate_surrogate_key(['state_slug', 'quarter_key', 'payment_category_code']) }}
        as state_category_transaction_key,
    {{ dbt_utils.generate_surrogate_key(['state_slug']) }} as state_key,
    quarter_key,
    {{ dbt_utils.generate_surrogate_key(['payment_category_code']) }} as payment_category_key,
    transaction_count,
    _loaded_at
from category_transactions
