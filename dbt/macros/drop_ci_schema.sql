{#
    Removes the schema a pull-request build created.

        dbt run-operation drop_ci_schema --target ci

    Refuses to run against anything that is not a CI schema, so a wrong
    --target or DBT_SCHEMA cannot drop real data.
#}
{% macro drop_ci_schema() %}
    {% if target.name != 'ci' or not target.schema.upper().startswith('CI_') %}
        {{ exceptions.raise_compiler_error(
            "drop_ci_schema only drops CI_ schemas on the ci target; got target '"
            ~ target.name ~ "', schema '" ~ target.schema ~ "'"
        ) }}
    {% endif %}

    {% do run_query('drop schema if exists ' ~ target.database ~ '.' ~ target.schema ~ ' cascade') %}
    {{ log('Dropped schema ' ~ target.database ~ '.' ~ target.schema, info=true) }}
{% endmacro %}
