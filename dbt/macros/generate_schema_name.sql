{#
    Where a model is built.

    prod:       the layer's own schema (STAGING, INTERMEDIATE, MARTS, REFERENCE)
    dev and ci: everything in the target schema, e.g. DEV or CI_PR_42

    Keeping non-prod runs inside one schema means a pull request can never
    write to a production schema, and cleaning up after it is one DROP SCHEMA.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if target.name == 'prod' and custom_schema_name is not none -%}
        {{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.schema }}
    {%- endif -%}
{%- endmacro %}
