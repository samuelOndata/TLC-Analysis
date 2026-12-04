# Gold trip star schema

## Grain

`gold.fct_trip` has one row per trip record carried forward from `silver.int_trips_validated`, identified by `trip_key`. The fact retains `bronze_row_id`, `batch_id`, `source_file`, and `source_month` for source lineage. It contains timestamps, distance, duration, passenger count, fare/charge components, `quality_status`, and `is_valid_trip`.

## Relationships

```mermaid
erDiagram
    DIM_DATE ||--o{ FCT_TRIP : pickup_date_key
    DIM_DATE ||--o{ FCT_TRIP : dropoff_date_key
    DIM_TIME ||--o{ FCT_TRIP : pickup_time_key
    DIM_PICKUP_ZONE ||--o{ FCT_TRIP : pickup_zone_id
    DIM_DROPOFF_ZONE ||--o{ FCT_TRIP : dropoff_zone_id
    DIM_PAYMENT_TYPE ||--o{ FCT_TRIP : payment_type_id
    DIM_RATE_CODE ||--o{ FCT_TRIP : rate_code_id

    DIM_ZONE ||--|| DIM_PICKUP_ZONE : role_view
    DIM_ZONE ||--|| DIM_DROPOFF_ZONE : role_view

    FCT_TRIP {
        text trip_key PK
        uuid bronze_row_id
        text batch_id
        text source_file
        text source_month
        int pickup_date_key FK
        int dropoff_date_key FK
        int pickup_time_key FK
        int pickup_zone_id FK
        int dropoff_zone_id FK
        int payment_type_id FK
        int rate_code_id FK
        numeric trip_distance
        numeric duration_min
        numeric fare_amount
        numeric tip_amount
        numeric total_amount
        text quality_status
        boolean is_valid_trip
    }

    DIM_DATE {
        int date_key PK
        date full_date
        int year
        int month
        int day_of_week
        boolean is_weekend
    }

    DIM_TIME {
        int time_key PK
        time minute_of_day
        text service_period
    }

    DIM_ZONE {
        int zone_id PK
        text borough
        text zone_name
        text service_zone
        boolean is_airport
    }

    DIM_PICKUP_ZONE {
        int zone_id PK
        text borough
        text zone_name
        text service_zone
        boolean is_airport
    }

    DIM_DROPOFF_ZONE {
        int zone_id PK
        text borough
        text zone_name
        text service_zone
        boolean is_airport
    }

    DIM_PAYMENT_TYPE {
        int payment_type_id PK
        text payment_type
    }

    DIM_RATE_CODE {
        int rate_code_id PK
        text rate_code
    }
```

`dim_pickup_zone` and `dim_dropoff_zone` are role-playing views over the physical `dim_zone` table. `pickup_date_key` and `dropoff_date_key` both reference `dim_date`. The current fact has a pickup time key only; drop-off time remains available as a timestamp rather than a separate time-dimension relationship. `vendor_id` is carried as a fact attribute (a degenerate dimension), not a separate dimension.

## Measures and quality use

The fact preserves additive source measures such as distance and reported fare/charge amounts. Business metrics are defined in [`engineering/dbt/metric_catalogue.yml`](../engineering/dbt/metric_catalogue.yml); most count/revenue/distance metrics use the catalogue's eligible-row helper columns. Valid-trip rate uses all records in approved periods as its denominator. Gold retains invalid and suspect rows so data-quality analysis can inspect them; consumers must follow each metric's eligibility policy.

Rate codes that are missing or unknown map to the explicit Unknown member in the rate dimension. This does not by itself disqualify the trip from non-rate metrics. Full model/column details and source lineage are in the [data dictionary](data_dictionary.md).

## Build the generated dbt documentation

The model descriptions, generation command, and steps to view or refresh the portable
site are documented in the [dbt model documentation guide](../engineering/dbt/README.md).
