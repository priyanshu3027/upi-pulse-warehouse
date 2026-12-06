{#
    2024 and 3 -> 20243. Sorts correctly and is readable in a query result.
    Both arguments are wrapped in brackets because callers pass expressions
    such as "calendar_year - 1".
#}
{% macro quarter_key(year_expression, quarter_expression) -%}
    (({{ year_expression }}) * 10 + ({{ quarter_expression }}))
{%- endmacro %}
