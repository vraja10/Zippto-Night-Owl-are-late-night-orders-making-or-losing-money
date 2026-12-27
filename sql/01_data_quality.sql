-- ============================================================================
-- 01_data_quality.sql
-- Zippto Night Owl Analytics — Raw Data Profiling & Cleaning Audit (DuckDB)
-- ============================================================================

-- 1. Raw order volume, source systems, and UTC timestamp count
select
    count(*) as raw_row_count,
    count(distinct order_id) as unique_order_ids,
    count(*) - count(distinct order_id) as total_duplicate_order_id_rows,
    sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) as utc_timestamp_rows,
    sum(case when source_system = 'app' then 1 else 0 end) as ist_timestamp_rows,
    sum(case when cast(is_test as boolean) then 1 else 0 end) as raw_test_rows
from raw_orders;

-- 2. City spelling variants in raw orders
select
    city as raw_city,
    case lower(trim(city))
        when 'bengaluru' then 'Bengaluru'
        when 'bangalore' then 'Bengaluru'
        when 'blr' then 'Bengaluru'
        when 'mumbai' then 'Mumbai'
        when 'bombay' then 'Mumbai'
        when 'gurugram' then 'Gurugram'
        when 'gurgaon' then 'Gurugram'
        when 'hyderabad' then 'Hyderabad'
        when 'hyd' then 'Hyderabad'
        else 'UNMAPPED'
    end as canonical_city,
    count(*) as raw_rows
from raw_orders
group by 1, 2
order by raw_rows desc;

-- 3. Order status distribution (raw vs cleaned)
select
    upper(trim(status)) as status,
    cast(is_test as boolean) as is_test,
    count(*) as raw_rows,
    count(distinct order_id) as unique_order_ids
from raw_orders
group by 1, 2
order by raw_rows desc;

-- 4. Duplicate order_id breakdown after UTC-to-IST & city standardization
with normalized as (
    select
        order_id,
        upper(trim(status)) as status,
        cast(is_test as boolean) as is_test,
        row_number() over (
            partition by order_id
            order by source_system asc, created_at asc
        ) as rn
    from raw_orders
)
select
    is_test,
    status,
    count(*) as duplicate_rows_removed
from normalized
where rn > 1
group by 1, 2
order by duplicate_rows_removed desc;

-- 5. Refund-to-parent-order linking audit
select
    count(*) as cleaned_refund_rows,
    sum(case when parent_order_id is not null then 1 else 0 end) as matched_to_delivered_parent,
    sum(case when parent_order_id is null then 1 else 0 end) as unmatched_refunds,
    round(sum(refund_amount), 2) as total_refund_inr
from refunds_cleaned;
