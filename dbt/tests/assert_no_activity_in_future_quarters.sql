-- A quarter that has not ended yet cannot have published figures. Rows here
-- would mean the year or quarter was read wrongly from a file path.

select
    activity.district_activity_key,
    activity.quarter_key,
    quarters.quarter_end_date
from {{ ref('fct_district_quarterly_activity') }} as activity
inner join {{ ref('dim_quarter') }} as quarters
    on activity.quarter_key = quarters.quarter_key
where quarters.quarter_end_date > current_date
