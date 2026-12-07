# UPI Pulse Warehouse: Batch ELT with Airflow, S3, Snowflake and dbt

A batch ELT pipeline for [PhonePe Pulse](https://github.com/PhonePe/pulse), the open dataset of digital payments in India. **Airflow** (in Docker) extracts the nested JSON files for every state, district and quarter since 2018 and lands them in **S3**; **Snowflake** loads them with `COPY INTO`; **dbt** turns them into a tested star schema. **GitHub Actions** lints the SQL and runs `dbt build` against a throwaway schema on every pull request.

| | |
|---|---|
| Source | 4 datasets, 4,994 JSON files, 35 quarters (2018 Q1 to 2026 Q3), 36 states and union territories, 790 districts |
| Warehouse | 13 dbt models in three layers, 2 seeds, 2 incremental fact tables |
| Checks | 115 dbt data tests and 4 source freshness checks on every run; 28 Python tests |
| Docs | [dbt docs site](https://priyanshu3027.github.io/upi-pulse-warehouse/): every model, column and test, with the lineage graph |

## Architecture

```mermaid
flowchart LR
    SRC["PhonePe Pulse<br/>GitHub repository<br/>(nested JSON)"]
    subgraph AF["Airflow (Docker, LocalExecutor)"]
        direction TB
        L["land_to_s3<br/>new and changed files only"]
        C["COPY INTO<br/>files not loaded before"]
        F["dbt source freshness"]
        B["dbt build<br/>models + tests"]
        L --> C --> F --> B
    end
    S3[("S3 landing bucket<br/>dataset / year= / quarter=")]
    subgraph SF["Snowflake"]
        direction TB
        RAW["RAW<br/>one VARIANT row per file"]
        STG["STAGING<br/>flattened views"]
        INT["INTERMEDIATE"]
        MART["MARTS<br/>star schema + reporting"]
        RAW --> STG --> INT --> MART
    end
    SRC --> L --> S3
    S3 -->|"storage integration"| RAW
    C -.-> RAW
    B -.-> STG
    CI["GitHub Actions<br/>sqlfluff + dbt build<br/>in CI_PR_n schema"] -.->|"every pull request"| SF
```

## The DAG

`upi_pulse_elt` runs every Monday. Each of the four datasets has its own task group, so one dataset failing does not hide what happened to the others.

```mermaid
flowchart LR
    subgraph G1["aggregated_transaction"]
        a1[land_to_s3] --> a2[create_raw_table] --> a3[copy_into_raw]
    end
    subgraph G2["map_transaction"]
        b1[land_to_s3] --> b2[create_raw_table] --> b3[copy_into_raw]
    end
    subgraph G3["map_user"]
        c1[land_to_s3] --> c2[create_raw_table] --> c3[copy_into_raw]
    end
    subgraph G4["map_merchant"]
        d1[land_to_s3] --> d2[create_raw_table] --> d3[copy_into_raw]
    end
    a3 & b3 & c3 & d3 --> deps[dbt_deps] --> fresh[dbt_source_freshness] --> build[dbt_build]
```

| Task | What it does |
|---|---|
| `land_to_s3` | Lists the source repository with one call to the Git Trees API, compares each file's blob SHA with a manifest kept in the bucket, and copies only new or revised files to `s3://<bucket>/phonepe_pulse/<dataset>/year=YYYY/quarter=Q/<state>.json`. Every download is checked against the SHA from the listing. |
| `create_raw_table` | `CREATE TABLE IF NOT EXISTS raw.<dataset>`: the whole document in a `VARIANT` column, plus the file path and load time. |
| `copy_into_raw` | `COPY INTO` from the external stage. Snowflake's load metadata skips files it has already loaded. |
| `dbt_source_freshness` | Fails the run if the source has stopped delivering (see below). |
| `dbt_build` | Seeds, models and tests in dependency order. A failing test skips everything downstream of it. |

### Incremental from end to end

Nothing is reprocessed unless it changed, and every step can be repeated safely:

| Step | What it skips | Why a re-run is safe |
|---|---|---|
| Extract | Files whose Git blob SHA is already in the manifest | The manifest is written only after every upload succeeded; a retry overwrites the same keys with the same bytes |
| Load | Files Snowflake has already loaded (name and checksum) | `COPY INTO` without `FORCE` never loads a file twice |
| Transform | Raw rows loaded before the fact table's newest `_loaded_at` | Facts are merged on a surrogate key, so a restated quarter replaces the old figures instead of adding rows |

A weekly run with nothing new makes four API calls, loads nothing, and merges zero rows.

PhonePe restates history: its latest release republished every quarter back to 2018 under new definitions. A restated file has a new SHA, so it is landed and loaded again; the staging models keep the newest version of each file, and the merge overwrites the fact rows.

## dbt project

```mermaid
flowchart LR
    r1[(raw.aggregated_transaction)] --> s1[stg_phonepe__state_category_transactions]
    r2[(raw.map_transaction)] --> s2[stg_phonepe__district_transactions]
    r3[(raw.map_user)] --> s3[stg_phonepe__district_users]
    r4[(raw.map_merchant)] --> s4[stg_phonepe__district_merchants]
    seed1[/india_states/] --> ds[dim_state]
    seed2[/payment_categories/] --> dp[dim_payment_category]
    s1 --> i2[int_state_quarterly_category_mix]
    s1 --> f1[fct_state_category_transactions]
    s2 & s3 & s4 --> i1[int_district_quarterly_activity]
    i1 --> dd[dim_district]
    i1 --> f2[fct_district_quarterly_activity]
    ds --> dd
    dq[dim_quarter]
    f2 & i2 & ds & dq --> rpt[rpt_state_quarterly_summary]
```

| Layer | Materialisation | Purpose |
|---|---|---|
| `staging` | view | One model per source table. Flattens the nested JSON (`LATERAL FLATTEN` over arrays and objects), reads state, year and quarter from the file path, casts types, keeps the newest version of each file. |
| `intermediate` | view | Joins the three district datasets onto one grain; pivots payment categories. |
| `marts/core` | table, **incremental** for facts | Star schema: two facts and four dimensions. |
| `marts/reporting` | table | `rpt_state_quarterly_summary`: totals, payment mix, quarter-on-quarter and year-on-year growth, share of national value. |

### Star schema

```mermaid
erDiagram
    dim_state ||--o{ dim_district : has
    dim_state ||--o{ fct_district_quarterly_activity : ""
    dim_district ||--o{ fct_district_quarterly_activity : ""
    dim_quarter ||--o{ fct_district_quarterly_activity : ""
    dim_state ||--o{ fct_state_category_transactions : ""
    dim_quarter ||--o{ fct_state_category_transactions : ""
    dim_payment_category ||--o{ fct_state_category_transactions : ""

    fct_district_quarterly_activity {
        string district_activity_key PK
        string district_key FK
        string state_key FK
        int quarter_key FK
        number transaction_count
        number transaction_amount_inr
        number registered_users
        number registered_merchants
    }
    fct_state_category_transactions {
        string state_category_transaction_key PK
        string state_key FK
        int quarter_key FK
        string payment_category_key FK
        number transaction_count
    }
    dim_state {
        string state_key PK
        string state_name
        string state_type
        string region
    }
    dim_district {
        string district_key PK
        string state_key FK
        string district_name
    }
    dim_quarter {
        int quarter_key PK
        date quarter_start_date
        string fiscal_year
        int previous_quarter_key
    }
    dim_payment_category {
        string payment_category_key PK
        string payment_category_name
    }
```

Rows after the full load: 27,411 in `fct_district_quarterly_activity`, 3,779 in `fct_state_category_transactions`, 790 districts, 36 states.

### Tests

115 data tests run inside `dbt build`, between the models they guard:

| Type | Count | Examples |
|---|---|---|
| `not_null` | 62 | keys, measures, load metadata |
| `unique` | 13 | every dimension and fact key |
| `relationships` | 12 | each fact key to its dimension; every state in the data to the reference seed |
| `accepted_values` | 8 | payment category is one of `P2P`, `Utility`, `Retail`; quarter is 1 to 4 |
| `dbt_utils.unique_combination_of_columns` | 6 | the grain of each staging and intermediate model |
| `dbt_utils.accepted_range` | 7 | counts and amounts are not negative; shares are 0 to 100 |
| `dbt_utils.expression_is_true` | 4 | date-dimension keys used for growth are correct; growth is present wherever a prior period exists |
| singular (SQL in `dbt/tests`) | 3 | see below |

The three singular tests check things a column test cannot:

- **District totals equal category totals.** The source publishes the same transactions twice: by district and by payment category. For all 1,260 state-quarters the two must add up to exactly the same number. This catches a missing file, a stale file on one side, or a flattening model that drops or duplicates rows.
- **Every state reports every loaded quarter.** A state silently missing from a quarter would understate national totals without any error.
- **No activity in a quarter that has not ended.**

Two of the tests exist because the source has already changed shape once: `accepted_values` on the payment category fails if PhonePe regroups its categories again, and `relationships` to the state seed fails if a state or union territory is added or renamed. In both cases the build stops before the marts are touched.

### Source freshness

`dbt source freshness` runs before `dbt build` and is a hard gate. `_loaded_at` only moves when the source publishes a new quarter or revises a file, so it measures how long it has been since the source last delivered anything. PhonePe publishes roughly two months after a quarter ends: the check warns after 120 days and fails the run after 240.

## CI

`.github/workflows/ci.yml` runs on every pull request:

| Job | What it checks |
|---|---|
| Python lint and unit tests | `ruff`, and the extraction code's tests against an in-memory source and bucket: first run lands everything, second run lands nothing, a revised file is landed again, a failed run leaves the manifest untouched |
| Airflow DAG integrity | The DAG imports under Airflow 3.4 with its pinned dependency set; `dbt_build` is downstream of every load and of the freshness check |
| SQL lint and dbt build | `sqlfluff` (Snowflake dialect, dbt templater), then `dbt build` into a schema named `CI_PR_<number>`. The incremental models are then built a second time, so their merge path and uniqueness tests run too. The schema is dropped at the end, even if a step failed. |

Outside `prod`, `generate_schema_name` puts every model in the single target schema, so a pull request cannot write to a production schema and cleaning up is one `DROP SCHEMA`.

`.github/workflows/docs.yml` runs when the dbt project changes on `main`: `dbt docs generate --static` reads the catalog from the production schemas, and the page is published to [GitHub Pages](https://priyanshu3027.github.io/upi-pulse-warehouse/).

## Example output

Top five states by payment value in 2026 Q3, from `marts.rpt_state_quarterly_summary`:

| State | Region | Value (₹ crore) | Avg. transaction (₹) | Merchant share of transactions | YoY growth | Share of national value |
|---|---|---:|---:|---:|---:|---:|
| Maharashtra | Western | 5,38,886 | 1,032.55 | 66.82% | 19.75% | 11.94% |
| Karnataka | Southern | 5,38,602 | 1,135.37 | 67.48% | 22.81% | 11.94% |
| Telangana | Southern | 5,17,194 | 1,277.27 | 66.19% | 23.47% | 11.46% |
| Andhra Pradesh | Southern | 4,65,276 | 1,361.99 | 61.54% | 21.97% | 10.31% |
| Uttar Pradesh | Central | 3,75,205 | 1,002.88 | 63.36% | 16.51% | 8.31% |

Across all states the data goes from 14.0 crore transactions in 2018 Q1 to 4,037 crore in 2026 Q3.

## Running it

You need Docker, an AWS account and a Snowflake account. Both have free tiers that are enough for this project.

### 1. AWS

Create a bucket and two identities: an IAM user that Airflow uses to write to the landing prefix, and an IAM role that Snowflake assumes to read it. The policies are in [`aws/`](aws); replace `BUCKET_NAME` in them first.

```bash
aws s3api create-bucket --bucket <bucket> --region <region> \
  --create-bucket-configuration LocationConstraint=<region>

aws iam create-user --user-name upi-pulse-airflow
aws iam put-user-policy --user-name upi-pulse-airflow --policy-name landing-writer \
  --policy-document file://aws/landing-writer-policy.json
aws iam create-access-key --user-name upi-pulse-airflow      # goes into .env
```

The role is created in step 2, once Snowflake has issued the values for its trust policy.

### 2. Snowflake

1. Generate a key pair for the service user (commands are in the script), then run [`snowflake/01_account_setup.sql`](snowflake/01_account_setup.sql) as `ACCOUNTADMIN`. It creates the warehouse, database, role, service user and storage integration, and ends with `DESCRIBE INTEGRATION`.
2. Put `STORAGE_AWS_IAM_USER_ARN` and `STORAGE_AWS_EXTERNAL_ID` from that output into `aws/snowflake-trust-policy.json` and create the role:

   ```bash
   aws iam create-role --role-name upi-pulse-snowflake \
     --assume-role-policy-document file://aws/snowflake-trust-policy.json
   aws iam put-role-policy --role-name upi-pulse-snowflake --policy-name landing-reader \
     --policy-document file://aws/snowflake-reader-policy.json
   ```

3. Run [`snowflake/02_raw_layer.sql`](snowflake/02_raw_layer.sql) to create the `RAW` schema, file format and external stage.

### 3. Airflow

```bash
cp .env.example .env        # fill in the AWS, Snowflake and Airflow values
docker compose up -d --build
```

Open http://localhost:8080 (user and password `airflow` unless changed in `.env`), unpause `upi_pulse_elt` and trigger it. The first run lands and loads all 4,994 files; later runs only what changed.

Connections are defined as environment variables in `docker-compose.yml`, so there is nothing to configure in the UI. Snowflake authentication is key-pair only; the private key is mounted read-only from wherever `SNOWFLAKE_PRIVATE_KEY_FILE` points and never enters the image or the repository.

### Working on the dbt project locally

```bash
pip install -r requirements-dev.txt
export SNOWFLAKE_ACCOUNT=... SNOWFLAKE_USER=UPI_PIPELINE_SVC
export SNOWFLAKE_PRIVATE_KEY_PATH=/path/to/snowflake_rsa_key.p8
export DBT_PROFILES_DIR=dbt DBT_SCHEMA=DEV_YOURNAME

dbt deps --project-dir dbt
dbt build --project-dir dbt       # builds into DEV_YOURNAME only
sqlfluff lint dbt/models dbt/tests
pytest                            # extraction tests; DAG tests need Airflow installed
```

### CI secrets

The `dbt` job needs two repository secrets: `SNOWFLAKE_ACCOUNT` and `SNOWFLAKE_PRIVATE_KEY` (the contents of the `.p8` file).

## Project layout

```text
airflow/
  Dockerfile                 Airflow 3.4 image + dbt in its own virtualenv
  dags/
    upi_pulse_elt.py         the DAG
    upi_pulse/
      config.py              datasets and settings
      source.py              GitHub tree listing, path parsing, verified download
      landing.py             manifest, plan, upload to S3
      sql/                   raw table DDL and COPY INTO
  tests/                     extraction tests and DAG integrity tests
aws/                         IAM policies for the bucket
dbt/
  models/staging/phonepe/    sources, freshness, flattening models
  models/intermediate/
  models/marts/core/         dimensions and incremental facts
  models/marts/reporting/
  seeds/                     states and payment categories
  macros/                    schema naming, file-path parsing, CI clean-up
  tests/                     singular tests
snowflake/                   one-time account and raw-layer setup
docker-compose.yml
.github/workflows/ci.yml     pull-request checks
.github/workflows/docs.yml   dbt docs site on GitHub Pages
```

## Design notes and limitations

- **ELT, not ETL.** Files are landed and loaded exactly as published. All parsing is in dbt, so a change in the source's JSON layout is fixed in a model and replayed from `RAW` without extracting again. The source did change layout between releases (five payment categories became three, an insurance section was replaced by merchants).
- **Restated history.** The source's own README warns that figures from before and after its restatement must not be joined into one series. The pipeline tracks the `main` branch, which carries one consistent restated series, and overwrites on restatement. It does not keep earlier versions of a quarter; a snapshot would be needed for that.
- **Deletions are not propagated.** If a revised file drops a district, the old fact row stays until a `dbt build --full-refresh`. This has not happened in the source so far.
- **Districts are identified by name.** A renamed district appears as a new one. `dim_district` records the first and last quarter each name was reported, which makes renames and newly created districts visible.
- **Registered users and merchants are life-to-date counts.** They are stored on the district fact for convenience but must not be summed across quarters; the model and column descriptions say so.
- **One Snowflake role.** The same role owns raw data, production models and CI schemas, which keeps a trial account simple. A real deployment would separate loader, transformer and CI roles.
- **LocalExecutor on one machine.** Enough for a weekly job of this size; a larger workload would move to a distributed executor without changing the DAG.

## Data source and licence

Data: [PhonePe Pulse](https://github.com/PhonePe/pulse), published by PhonePe under the [Community Data License Agreement – Permissive – Version 2.0](https://github.com/PhonePe/pulse/blob/main/LICENSE). This repository contains no PhonePe data; the pipeline downloads it at run time.

Code: MIT, see [LICENSE](LICENSE).
