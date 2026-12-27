-- ============================================================================
-- 03_unit_economics.sql
-- Zippto Night Owl Analytics — Unit Economics & Profitability Breakdown
-- ============================================================================

-- 1. Night vs Day full P&L waterfall since launch
with order_agg as (
    select
        day_or_night,
        count(*) as orders,
        sum(gmv) as gross_gmv,
        sum(discount) as discounts,
        sum(refund_amount) as refunds,
        sum(net_gmv) as net_gmv,
        sum(delivery_fee) as delivery_fees,
        sum(gross_margin_goods) as gross_margin_goods,
        sum(net_revenue) as net_revenue,
        sum(rider_cost) as rider_cost,
        sum(packaging_cost) as packaging_cost,
        sum(variable_cm) as variable_cm
    from orders_delivered
    where since_launch = true
    group by day_or_night
),
store_agg as (
    select
        'Night' as day_or_night,
        sum(store_night_cost) as night_store_cost
    from store_nights
)
select
    o.day_or_night,
    o.orders,
    round(o.gross_gmv, 2) as gross_gmv_inr,
    round(o.discounts, 2) as discounts_inr,
    round(o.refunds, 2) as refunds_inr,
    round(o.net_gmv, 2) as net_gmv_inr,
    round(o.delivery_fees, 2) as delivery_fees_inr,
    round(o.net_revenue, 2) as net_revenue_inr,
    round(o.rider_cost, 2) as rider_cost_inr,
    round(o.packaging_cost, 2) as packaging_cost_inr,
    round(coalesce(s.night_store_cost, 0.0), 2) as night_store_cost_inr,
    round(o.variable_cm - coalesce(s.night_store_cost, 0.0), 2) as contribution_margin_inr,
    round((o.variable_cm - coalesce(s.night_store_cost, 0.0)) / o.orders, 2) as cm_per_order_inr,
    round(100.0 * (o.variable_cm - coalesce(s.night_store_cost, 0.0)) / o.net_revenue, 2) as cm_pct_of_net_rev
from order_agg o
left join store_agg s on o.day_or_night = s.day_or_night
order by o.day_or_night desc;

-- 2. Night profitability by city (including all store-nights)
with city_orders as (
    select
        city,
        count(*) as night_orders,
        sum(gmv) as gross_gmv,
        sum(net_gmv) as net_gmv,
        sum(net_revenue) as net_revenue,
        sum(rider_cost) as rider_cost,
        sum(packaging_cost) as packaging_cost,
        sum(variable_cm) as variable_cm
    from orders_delivered
    where since_launch = true and is_night = true
    group by city
),
city_stores as (
    select
        city,
        count(*) as store_nights,
        sum(store_night_cost) as night_store_cost
    from store_nights
    group by city
)
select
    c.city,
    c.night_orders,
    s.store_nights,
    round(c.night_orders * 1.0 / s.store_nights, 2) as avg_orders_per_store_night,
    round(c.net_revenue, 2) as net_revenue_inr,
    round(c.rider_cost, 2) as rider_cost_inr,
    round(c.packaging_cost, 2) as packaging_cost_inr,
    round(s.night_store_cost, 2) as night_store_cost_inr,
    round(c.variable_cm - s.night_store_cost, 2) as contribution_margin_inr,
    round((c.variable_cm - s.night_store_cost) / c.night_orders, 2) as cm_per_order_inr
from city_orders c
join city_stores s on c.city = s.city
order by cm_per_order_inr desc;

-- 3. Hourly unit economics (variable CM and store-night allocation for night hours)
with hourly as (
    select
        hour,
        day_or_night,
        count(*) as orders,
        round(avg(gmv), 2) as aov_inr,
        round(avg(net_revenue), 2) as avg_net_rev_inr,
        round(avg(rider_cost), 2) as rider_cost_inr,
        round(avg(packaging_cost), 2) as packaging_cost_inr,
        round(avg(variable_cm), 2) as avg_variable_cm_inr,
        sum(variable_cm) as total_variable_cm_inr
    from orders_delivered
    where since_launch = true
    group by hour, day_or_night
)
select *
from hourly
order by hour asc;
