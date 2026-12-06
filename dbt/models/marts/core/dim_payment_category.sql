with categories as (

    select * from {{ ref('payment_categories') }}

)

select
    {{ dbt_utils.generate_surrogate_key(['payment_category_code']) }} as payment_category_key,
    payment_category_code,
    payment_category_name,
    payment_category_description
from categories
