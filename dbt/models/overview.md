{% docs __overview__ %}
# UPI Pulse Warehouse

Documentation of the dbt project in [UPI Pulse Warehouse](https://github.com/priyanshu3027/upi-pulse-warehouse), a batch ELT pipeline for [PhonePe Pulse](https://github.com/PhonePe/pulse), the open dataset of digital payments in India by state, district and quarter since 2018.

Airflow lands the source JSON files in S3, and Snowflake loads them unchanged into the `RAW` tables listed under **Sources**. Everything after that is built by dbt:

| Layer | Schema | Models |
| --- | --- | --- |
| Staging | `STAGING` | Four views, one per source table, that flatten the nested JSON into one row per state or district and quarter (and payment category, where the source has one) |
| Intermediate | `INTERMEDIATE` | District activity per quarter, and each state's payment-category mix |
| Marts | `MARTS` | Four dimensions (state, district, quarter, payment category), two incremental fact tables and a state summary for reporting |
| Seeds | `REFERENCE` | States with their regions, and the payment categories |

## How to read this site

- The blue button at the bottom right opens the **lineage graph**, from the sources through to the reporting model.
- Each model's page lists its columns, the tests on them and the SQL, and what it depends on and feeds.
- The **Database** tab shows the same models as tables and views in Snowflake. Row counts and sizes were read from Snowflake when the site was generated.

The site is rebuilt by GitHub Actions whenever the dbt project changes on `main`.
{% enddocs %}
