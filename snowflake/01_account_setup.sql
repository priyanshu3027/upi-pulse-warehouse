-- One-time account setup. Run as ACCOUNTADMIN in a Snowsight worksheet
-- ("Run All"), after replacing the three <placeholders>.
--
-- Creates a warehouse, a database, one role that owns the database, and a
-- service user for Airflow, dbt and CI. The service user is TYPE = SERVICE:
-- it has no password and can only authenticate with its RSA key pair.

use role accountadmin;

create warehouse if not exists upi_wh
    warehouse_size = 'XSMALL'
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true;

create database if not exists upi_pulse;

create role if not exists upi_transformer;
grant role upi_transformer to role sysadmin;
grant usage, operate on warehouse upi_wh to role upi_transformer;
grant ownership on database upi_pulse to role upi_transformer copy current grants;

-- Generate the key pair first:
--   openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out snowflake_rsa_key.p8 -nocrypt
--   openssl rsa -in snowflake_rsa_key.p8 -pubout -out snowflake_rsa_key.pub
-- and paste the public key here without its BEGIN/END lines.
create user if not exists upi_pipeline_svc
    type = service
    default_role = upi_transformer
    default_warehouse = upi_wh
    default_namespace = upi_pulse
    rsa_public_key = '<public key>';
grant role upi_transformer to user upi_pipeline_svc;

-- Snowflake reads the landing bucket by assuming an IAM role, so no AWS keys
-- are stored in Snowflake. Only the landing prefix is allowed.
create storage integration if not exists upi_pulse_s3
    type = external_stage
    storage_provider = 's3'
    enabled = true
    storage_aws_role_arn = 'arn:aws:iam::<aws account id>:role/upi-pulse-snowflake'
    storage_allowed_locations = ('s3://<bucket>/phonepe_pulse/');
grant usage on integration upi_pulse_s3 to role upi_transformer;

-- STORAGE_AWS_IAM_USER_ARN and STORAGE_AWS_EXTERNAL_ID from this output go
-- into the IAM role's trust policy (see the README).
describe integration upi_pulse_s3;
