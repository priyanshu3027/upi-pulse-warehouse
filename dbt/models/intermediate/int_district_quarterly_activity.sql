-- Brings the three district-level datasets onto one row per district and quarter.
-- Merchant figures do not exist for every early quarter, so the list of
-- district-quarters is built from all three sources before joining them back.

with transactions as (

    select * from {{ ref('stg_phonepe__district_transactions') }}

),

users as (

    select * from {{ ref('stg_phonepe__district_users') }}

),

merchants as (

    select * from {{ ref('stg_phonepe__district_merchants') }}

),

reported_keys as (

    select
        state_slug,
        district_name,
        calendar_year,
        calendar_quarter,
        quarter_key
    from transactions

    union all

    select
        state_slug,
        district_name,
        calendar_year,
        calendar_quarter,
        quarter_key
    from users

    union all

    select
        state_slug,
        district_name,
        calendar_year,
        calendar_quarter,
        quarter_key
    from merchants

),

district_quarters as (

    select distinct
        state_slug,
        district_name,
        calendar_year,
        calendar_quarter,
        quarter_key
    from reported_keys

),

joined as (

    select
        district_quarters.state_slug,
        district_quarters.district_name,
        district_quarters.calendar_year,
        district_quarters.calendar_quarter,
        district_quarters.quarter_key,
        transactions.transaction_count,
        transactions.transaction_amount_inr,
        users.registered_users,
        merchants.registered_merchants,
        -- Newest load among the sources: when any one of them is revised, the
        -- incremental fact picks this row up again.
        greatest_ignore_nulls(
            transactions._loaded_at,
            users._loaded_at,
            merchants._loaded_at
        ) as _loaded_at
    from district_quarters
    left join transactions
        on
            district_quarters.state_slug = transactions.state_slug
            and district_quarters.district_name = transactions.district_name
            and district_quarters.quarter_key = transactions.quarter_key
    left join users
        on
            district_quarters.state_slug = users.state_slug
            and district_quarters.district_name = users.district_name
            and district_quarters.quarter_key = users.quarter_key
    left join merchants
        on
            district_quarters.state_slug = merchants.state_slug
            and district_quarters.district_name = merchants.district_name
            and district_quarters.quarter_key = merchants.quarter_key

)

select * from joined
