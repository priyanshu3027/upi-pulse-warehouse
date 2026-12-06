-- One row per landed file. The document is kept whole in a VARIANT column:
-- flattening it is dbt's job, so a change in the source's JSON layout can be
-- fixed in a model and replayed without loading the files again.
create table if not exists raw.{{ params.dataset }} (
    payload variant not null,
    _source_file varchar not null,
    _file_last_modified timestamp_ntz,
    _loaded_at timestamp_ltz not null
)
comment = 'PhonePe Pulse {{ params.dataset }} files, loaded as published';
