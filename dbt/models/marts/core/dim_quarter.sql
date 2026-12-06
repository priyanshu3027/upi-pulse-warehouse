-- Calendar quarters from the first quarter PhonePe Pulse covers up to the
-- current one. India's financial year runs from April to March, so January to
-- March 2025 is the fourth quarter of FY2024-25.

with quarter_starts as (

    {{ dbt_utils.date_spine(
        datepart="quarter",
        start_date="to_date('2018-01-01')",
        end_date="dateadd(quarter, 1, date_trunc('quarter', current_date))"
    ) }}

),

quarters as (

    select
        date_quarter::date as quarter_start_date,
        year(date_quarter) as calendar_year,
        quarter(date_quarter) as calendar_quarter,
        case when month(date_quarter) >= 4 then year(date_quarter) else year(date_quarter) - 1 end
            as fiscal_year_start
    from quarter_starts

)

select
    {{ quarter_key('calendar_year', 'calendar_quarter') }} as quarter_key,
    quarter_start_date,
    last_day(quarter_start_date, 'quarter') as quarter_end_date,
    calendar_year,
    calendar_quarter,
    calendar_year::varchar || ' Q' || calendar_quarter::varchar as quarter_label,
    'FY' || fiscal_year_start::varchar || '-' || right((fiscal_year_start + 1)::varchar, 2) as fiscal_year,
    mod(calendar_quarter + 2, 4) + 1 as fiscal_quarter,
    {{ quarter_key(
        'year(dateadd(quarter, -1, quarter_start_date))',
        'quarter(dateadd(quarter, -1, quarter_start_date))'
    ) }} as previous_quarter_key,
    {{ quarter_key('calendar_year - 1', 'calendar_quarter') }} as same_quarter_last_year_key
from quarters
