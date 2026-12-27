-- ============================================================================
-- 02_business_questions.sql
-- Zippto Night Owl Analytics — All 12 Business Questions (DuckDB SQL)
-- ============================================================================

-- Q1: How many delivered orders are there after cleaning across all 16 weeks?
-- [Q1]
select
    count(*) as delivered_orders_16_weeks
from orders_delivered;

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank cities.
-- [Q2]
select
    city,
    count(*) as delivered_orders,
    round(sum(gmv), 2) as gross_gmv_inr,
    round(sum(refund_amount), 2) as refunds_inr,
    round(sum(net_gmv), 2) as net_gmv_inr,
    dense_rank() over (order by sum(net_gmv) desc) as city_rank
from orders_delivered
where since_launch = true
group by city
order by net_gmv_inr desc;

-- Q3: What percentage of orders since launch are night orders?
-- [Q3]
select
    count(*) as total_orders_since_launch,
    sum(case when is_night then 1 else 0 end) as night_orders_since_launch,
    sum(case when not is_night then 1 else 0 end) as day_orders_since_launch,
    round(100.0 * sum(case when is_night then 1 else 0 end) / count(*), 4) as night_order_share_pct
from orders_delivered
where since_launch = true;

-- Q4: What is the average order value (GMV) of night and day orders since launch?
-- [Q4]
select
    day_or_night,
    count(*) as delivered_orders,
    round(avg(gmv), 2) as avg_order_value_gmv_inr,
    round(avg(net_gmv), 2) as avg_net_gmv_inr
from orders_delivered
where since_launch = true
group by day_or_night
order by day_or_night desc;

-- Q5: What is the on-time delivery percentage for night and day orders since launch?
-- [Q5]
select
    day_or_night,
    count(*) as delivered_orders,
    sum(case when is_on_time then 1 else 0 end) as on_time_orders,
    round(100.0 * avg(case when is_on_time then 1.0 else 0.0 end), 2) as on_time_pct,
    round(avg(delivered_minutes), 2) as avg_delivered_minutes,
    round(avg(promised_minutes), 2) as avg_promised_minutes
from orders_delivered
where since_launch = true
group by day_or_night
order by day_or_night desc;

-- Q6: What is the contribution margin per order for night and day orders since launch?
-- Includes all applicable costs, including store-nights with zero orders.
-- [Q6]
with order_econ as (
    select
        day_or_night,
        count(*) as delivered_orders,
        sum(net_revenue) as total_net_revenue,
        sum(rider_cost) as total_rider_cost,
        sum(packaging_cost) as total_packaging_cost,
        sum(variable_cm) as total_variable_cm
    from orders_delivered
    where since_launch = true
    group by day_or_night
),
fixed_store_costs as (
    select
        'Night' as day_or_night,
        count(*) as store_nights_count,
        sum(store_night_cost) as total_night_store_cost
    from store_nights
)
select
    o.day_or_night,
    o.delivered_orders,
    round(o.total_net_revenue, 2) as total_net_revenue_inr,
    round(o.total_rider_cost, 2) as total_rider_cost_inr,
    round(o.total_packaging_cost, 2) as total_packaging_cost_inr,
    round(coalesce(f.total_night_store_cost, 0.0), 2) as total_night_store_cost_inr,
    round(o.total_variable_cm - coalesce(f.total_night_store_cost, 0.0), 2) as contribution_margin_inr,
    round((o.total_variable_cm - coalesce(f.total_night_store_cost, 0.0)) / o.delivered_orders, 2) as cm_per_order_inr
from order_econ o
left join fixed_store_costs f
    on o.day_or_night = f.day_or_night
order by o.day_or_night desc;

-- Q7: Which city has the most negative contribution margin per night order?
-- [Q7]
with city_night_orders as (
    select
        city,
        count(*) as night_orders,
        sum(net_revenue) as net_revenue_inr,
        sum(rider_cost) as rider_cost_inr,
        sum(packaging_cost) as packaging_cost_inr,
        sum(variable_cm) as variable_cm_inr
    from orders_delivered
    where since_launch = true
      and is_night = true
    group by city
),
city_store_nights as (
    select
        city,
        count(*) as store_nights,
        sum(store_night_cost) as night_store_cost_inr
    from store_nights
    group by city
)
select
    c.city,
    c.night_orders,
    s.store_nights,
    round(c.variable_cm_inr - s.night_store_cost_inr, 2) as night_cm_inr,
    round((c.variable_cm_inr - s.night_store_cost_inr) / c.night_orders, 2) as night_cm_per_order_inr
from city_night_orders c
join city_store_nights s
    on c.city = s.city
order by night_cm_per_order_inr asc;

-- Q8: What percentage of customers with >=1 night order since launch placed 2+ night orders?
-- [Q8]
with customer_night_counts as (
    select
        customer_id,
        count(*) as night_order_count
    from orders_delivered
    where since_launch = true
      and is_night = true
    group by customer_id
)
select
    count(*) as night_customers,
    sum(case when night_order_count >= 2 then 1 else 0 end) as repeat_night_customers,
    round(100.0 * sum(case when night_order_count >= 2 then 1 else 0 end) / count(*), 2) as night_repeat_rate_pct
from customer_night_counts;

-- Q9: What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?
-- [Q9]
select
    day_or_night,
    count(*) as delivered_orders,
    sum(case when is_refunded then 1 else 0 end) as refunded_orders,
    round(sum(gmv), 2) as gross_gmv_inr,
    round(sum(refund_amount), 2) as refunded_gmv_inr,
    round(100.0 * sum(refund_amount) / sum(gmv), 2) as refund_rate_gmv_pct,
    round(100.0 * sum(case when is_refunded then 1 else 0 end) / count(*), 2) as refunded_order_share_pct
from orders_delivered
where since_launch = true
group by day_or_night
order by day_or_night desc;

-- Q10: How many duplicate order rows were removed?
-- [Q10]
with dedup as (
    select
        order_id,
        cast(is_test as boolean) as is_test,
        upper(trim(status)) as status,
        row_number() over (
            partition by order_id
            order by source_system asc, created_at asc
        ) as rn
    from raw_orders
)
select
    count(*) as total_duplicate_order_rows_removed,
    sum(case when not is_test then 1 else 0 end) as non_test_duplicate_rows_removed,
    sum(case when is_test then 1 else 0 end) as test_duplicate_rows_removed
from dedup
where rn > 1;

-- Q11: How many raw rows have timestamps stamped in UTC?
-- [Q11]
select
    count(*) as total_raw_rows,
    sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) as utc_timestamp_rows,
    round(100.0 * sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) / count(*), 2) as utc_share_pct
from raw_orders;

-- Q12: Night order frequency per assigned user for treatment vs control, and % lift?
-- Intention-to-treat (includes all 42,000 assigned users, including zero-order users).
-- [Q12]
with user_night_orders as (
    select
        customer_id,
        count(*) as night_orders
    from orders_delivered
    where since_launch = true
      and is_night = true
    group by customer_id
),
user_level as (
    select
        e.customer_id,
        e.experiment_group,
        coalesce(u.night_orders, 0) as night_orders
    from experiment_assignment e
    left join user_night_orders u
        on e.customer_id = u.customer_id
),
group_stats as (
    select
        experiment_group,
        count(*) as assigned_users,
        sum(night_orders) as total_night_orders,
        avg(night_orders * 1.0) as night_orders_per_user,
        avg(case when night_orders > 0 then 1.0 else 0.0 end) as night_conversion_rate
    from user_level
    group by experiment_group
)
select
    experiment_group,
    assigned_users,
    total_night_orders,
    round(night_orders_per_user, 6) as night_orders_per_user,
    round(100.0 * night_conversion_rate, 2) as night_conversion_pct,
    round(
        100.0 * (
            max(case when experiment_group = 'free_delivery' then night_orders_per_user end) over ()
            - max(case when experiment_group = 'control' then night_orders_per_user end) over ()
        ) / max(case when experiment_group = 'control' then night_orders_per_user end) over (),
        2
    ) as lift_pct
from group_stats
order by experiment_group desc;
