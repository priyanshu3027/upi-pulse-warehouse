{#
    The source writes district names in lower case with a trailing " district",
    e.g. "north twenty four parganas district". Returns "North Twenty Four Parganas".
#}
{% macro clean_district_name(column) -%}
    initcap(trim(regexp_replace(lower({{ column }}), '[[:space:]]+district$', '')))
{%- endmacro %}
