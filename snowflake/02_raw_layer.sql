-- One-time setup of the raw layer. Run as the pipeline role, after
-- 01_account_setup.sql and after the IAM role's trust policy is in place.
-- Replace <bucket>.
--
-- The raw tables themselves are created by the DAG (create_raw_table.sql),
-- so adding a dataset is one entry in upi_pulse/config.py.

use role upi_transformer;
use database upi_pulse;

create schema if not exists raw;

-- Each source file is a single JSON document, loaded as one VARIANT row.
create file format if not exists raw.json_file
    type = json;

create stage if not exists raw.phonepe_pulse_stage
    url = 's3://<bucket>/phonepe_pulse/'
    storage_integration = upi_pulse_s3
    file_format = raw.json_file;

-- Should list the landed files once the DAG has run:
list @raw.phonepe_pulse_stage pattern = '.*map_user/year=2026/.*';
