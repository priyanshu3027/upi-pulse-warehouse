-- Loads every staged file of this dataset that has not been loaded before.
-- COPY INTO keeps load metadata per file (name and checksum), so running this
-- again, or re-running a failed DAG run, never loads the same file twice.
-- A file whose content the source revised has a new checksum and is loaded
-- again; the staging models keep the newest version of each file.
copy into raw.{{ params.dataset }} (payload, _source_file, _file_last_modified, _loaded_at)
from (
    select
        $1,
        metadata$filename,
        metadata$file_last_modified,
        metadata$start_scan_time
    from @raw.phonepe_pulse_stage/{{ params.dataset }}/
)
file_format = (format_name = 'raw.json_file')
pattern = '.*[.]json'
on_error = abort_statement;
