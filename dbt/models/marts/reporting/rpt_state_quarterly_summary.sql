-- One row per state and quarter, ready for a dashboard: totals, payment mix,
-- growth against the previous quarter and the same quarter a year earlier,
-- and the state's share of national payment value.
--
-- Rebuilt in full on every run: growth and rank for a quarter depend on other
-- rows, so merging only the newly loaded rows would leave stale values behind.

with district_activity as (

    select * from {{ ref('fct_district_quarterly_activity') }}

),

category_mix as (

    select * from {{ ref('int_state_quarterly_category_mix') }}

),

states as (

    select * from {{ ref('dim_state') }}

),

quarters as (

    select * from {{ ref('dim_quarter') }}

),

state_totals as (

    select
        state_key,
        quarter_key,
        count(*) as reporting_districts,
        sum(transaction_count) as transaction_count,
        sum(transaction_amount_inr) as transaction_amount_inr,
        sum(registered_users) as registered_users,
        sum(registered_merchants) as registered_merchants
    from district_activity
    group by
        state_key,
        quarter_key

),

-- Earlier periods are found through the keys on the quarter dimension rather
-- than with lag(), so a missing quarter gives a null instead of a comparison
-- against the wrong period.
with_comparisons as (

    select
        state_totals.state_key,
        state_totals.quarter_key,
        state_totals.reporting_districts,
        state_totals.transaction_count,
        state_totals.transaction_amount_inr,
        state_totals.registered_users,
        state_totals.registered_merchants,
        previous_quarter.transaction_amount_inr as previous_quarter_amount_inr,
        last_year.transaction_amount_inr as same_quarter_last_year_amount_inr
    from state_totals
    inner join quarters
        on state_totals.quarter_key = quarters.quarter_key
    left join state_totals as previous_quarter
        on
            state_totals.state_key = previous_quarter.state_key
            and quarters.previous_quarter_key = previous_quarter.quarter_key
    left join state_totals as last_year
        on
            state_totals.state_key = last_year.state_key
            and quarters.same_quarter_last_year_key = last_year.quarter_key

)

select
    {{ dbt_utils.generate_surrogate_key(['with_comparisons.state_key', 'with_comparisons.quarter_key']) }}
        as state_quarter_key,
    with_comparisons.state_key,
    with_comparisons.quarter_key,
    states.state_name,
    states.state_type,
    states.region,
    quarters.quarter_label,
    quarters.quarter_start_date,
    quarters.fiscal_year,
    with_comparisons.reporting_districts,
    with_comparisons.transaction_count,
    with_comparisons.transaction_amount_inr,
    round(div0(with_comparisons.transaction_amount_inr, with_comparisons.transaction_count), 2)
        as average_transaction_value_inr,
    with_comparisons.registered_users,
    with_comparisons.registered_merchants,
    round(div0(with_comparisons.transaction_count, with_comparisons.registered_users), 2)
        as transactions_per_registered_user,
    category_mix.p2p_transaction_count,
    category_mix.utility_transaction_count,
    category_mix.merchant_transaction_count,
    category_mix.p2p_share_pct,
    category_mix.utility_share_pct,
    category_mix.merchant_share_pct,
    round(
        100 * (with_comparisons.transaction_amount_inr - with_comparisons.previous_quarter_amount_inr)
        / nullif(with_comparisons.previous_quarter_amount_inr, 0),
        2
    ) as amount_growth_qoq_pct,
    round(
        100 * (with_comparisons.transaction_amount_inr - with_comparisons.same_quarter_last_year_amount_inr)
        / nullif(with_comparisons.same_quarter_last_year_amount_inr, 0),
        2
    ) as amount_growth_yoy_pct,
    round(
        100 * ratio_to_report(with_comparisons.transaction_amount_inr)
            over (partition by with_comparisons.quarter_key),
        3
    ) as share_of_national_amount_pct,
    rank() over (
        partition by with_comparisons.quarter_key
        order by with_comparisons.transaction_amount_inr desc
    ) as national_rank_by_amount
from with_comparisons
inner join states
    on with_comparisons.state_key = states.state_key
inner join quarters
    on with_comparisons.quarter_key = quarters.quarter_key
left join category_mix
    on
        states.state_slug = category_mix.state_slug
        and with_comparisons.quarter_key = category_mix.quarter_key
