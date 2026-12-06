-- One row per state and quarter with the payment categories side by side.
-- The source guarantees the three categories are mutually exclusive and add
-- up to the state's total transactions.

with category_transactions as (

    select * from {{ ref('stg_phonepe__state_category_transactions') }}

),

pivoted as (

    select
        state_slug,
        quarter_key,
        sum(case when payment_category_code = 'P2P' then transaction_count else 0 end) as p2p_transaction_count,
        sum(case when payment_category_code = 'Utility' then transaction_count else 0 end)
            as utility_transaction_count,
        sum(case when payment_category_code = 'Retail' then transaction_count else 0 end)
            as merchant_transaction_count,
        sum(transaction_count) as total_transaction_count
    from category_transactions
    group by
        state_slug,
        quarter_key

)

select
    state_slug,
    quarter_key,
    p2p_transaction_count,
    utility_transaction_count,
    merchant_transaction_count,
    total_transaction_count,
    round(100 * div0(p2p_transaction_count, total_transaction_count), 2) as p2p_share_pct,
    round(100 * div0(utility_transaction_count, total_transaction_count), 2) as utility_share_pct,
    round(100 * div0(merchant_transaction_count, total_transaction_count), 2) as merchant_share_pct
from pivoted
