{{
    config(
        materialized='incremental',
        incremental_strategy='merge',
        unique_key='district_activity_key',
        on_schema_change='fail'
    )
}}

-- Grain: one row per district and quarter.
--
-- Transaction count and amount are activity within the quarter and can be
-- summed across districts and quarters. Registered users and merchants are
-- life-to-date counts as at the end of the quarter: they can be summed across
-- districts, but not across quarters.
--
-- Incremental: see fct_state_category_transactions.

with activity as (

    select staged.*
    from {{ ref('int_district_quarterly_activity') }} as staged

    {% if is_incremental() %}
        where
            staged._loaded_at > (
                select coalesce(max(loaded._loaded_at), '1900-01-01'::timestamp_ltz)
                from {{ this }} as loaded
            )
    {% endif %}

)

select
    {{ dbt_utils.generate_surrogate_key(['state_slug', 'district_name', 'quarter_key']) }} as district_activity_key,
    {{ dbt_utils.generate_surrogate_key(['state_slug', 'district_name']) }} as district_key,
    {{ dbt_utils.generate_surrogate_key(['state_slug']) }} as state_key,
    quarter_key,
    transaction_count,
    transaction_amount_inr,
    registered_users,
    registered_merchants,
    _loaded_at
from activity
