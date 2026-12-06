{#
    One row per landed file, with the state, year and quarter read from its path:

        phonepe_pulse/map_user/year=2024/quarter=3/tamil-nadu.json

    The payload itself does not say which state or quarter it describes, so the
    path is the only place that information exists.

    When the source revises a file it is landed and loaded again, which leaves
    two rows for the same path in the raw table. Only the newest is kept.
#}
{% macro latest_file_versions(relation) %}
    select
        payload,
        _source_file,
        _loaded_at,
        regexp_substr(_source_file, '([^/]+)[.]json$', 1, 1, 'e', 1) as state_slug,
        regexp_substr(_source_file, 'year=([0-9]{4})', 1, 1, 'e', 1)::int as calendar_year,
        regexp_substr(_source_file, 'quarter=([1-4])', 1, 1, 'e', 1)::int as calendar_quarter
    from {{ relation }}
    qualify row_number() over (partition by _source_file order by _loaded_at desc) = 1
{% endmacro %}
