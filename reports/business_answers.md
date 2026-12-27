# Zippto Night Owl — 12 Business Questions & Verified DuckDB SQL Answers

## Consolidated Answer Table

| ID | Business Question | Verified Answer |
|---|---|---|
| **Q1** | How many delivered orders are there after cleaning across all 16 weeks? | 316,981 delivered orders |
| **Q2** | What is the net GMV (GMV minus refunds) by city since launch? Rank cities. | #1 Bengaluru: INR 32,123,771.74 \| #2 Mumbai: INR 29,164,027.49 \| #3 Gurugram: INR 17,017,372.66 \| #4 Hyderabad: INR 16,815,852.52 |
| **Q3** | What percentage of orders since launch are night orders? | 16.89% (29,343 / 173,726) |
| **Q4** | What is the average order value (GMV) of night and day orders since launch? | Night: INR 475.08 \| Day: INR 575.30 |
| **Q5** | What is the on-time delivery percentage for night and day orders since launch? | Night: 80.31% \| Day: 66.58% |
| **Q6** | What is the contribution margin per order for night and day orders since launch? | Night: INR -21.52/order \| Day: INR 97.17/order |
| **Q7** | Which city has the most negative contribution margin per night order? | Hyderabad (INR -52.14/night order) |
| **Q8** | What percentage of customers with at least one night order placed two or more night orders? | 85.72% (7,687 / 8,968 night customers) |
| **Q9** | What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch? | Night: 2.72% \| Day: 1.81% |
| **Q10** | How many duplicate order rows were removed? | 3,702 duplicate rows removed (3,685 non-test, 17 test) |
| **Q11** | How many raw rows have timestamps stamped in UTC? | 102,224 UTC rows (30.04% of 340,249 raw rows) |
| **Q12** | What is the night order frequency per assigned user for treatment and control groups, and what is the percentage lift? | Free Delivery: 0.7467 \| Control: 0.6501 \| Lift: +14.85% |

---

## Detailed Breakdown (SQL, Methodology & Interpretation)

### Q1. How many delivered orders are there after cleaning across all 16 weeks?
- **Verified Answer:** 316,981 delivered orders
- **Business Interpretation:** Across Weeks 1-16, Zippto fulfilled 316,981 valid customer-delivered orders after removing duplicates, QA test orders, cancellations, and refund rows.
- **Calculation Methodology:** Count unique order_id rows with is_test=False and status='DELIVERED' after UTC->IST conversion, city standardization, and separating -R refund rows.
- **Assumptions:** Excludes 8,661 unique cancelled orders, 900 unique test orders, 10,005 refund rows, and 3,702 duplicate order_id rows.

```sql
select
    count(*) as delivered_orders_16_weeks
from orders_delivered
```

### Q2. What is the net GMV (GMV minus refunds) by city since launch? Rank cities.
- **Verified Answer:** #1 Bengaluru: INR 32,123,771.74 | #2 Mumbai: INR 29,164,027.49 | #3 Gurugram: INR 17,017,372.66 | #4 Hyderabad: INR 16,815,852.52
- **Business Interpretation:** Bengaluru leads Net GMV since launch at INR 32,123,771.74 across 58,749 orders, followed by Mumbai.
- **Calculation Methodology:** Filter delivered orders placed on or after 2026-09-28 00:00 IST; subtract parent-linked refund amounts from gross GMV and rank cities descending.
- **Assumptions:** Refunds (-R) inherit their parent order's launch eligibility, city, and day/night classification.

```sql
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
order by net_gmv_inr desc
```

### Q3. What percentage of orders since launch are night orders?
- **Verified Answer:** 16.89% (29,343 / 173,726)
- **Business Interpretation:** Midnight deliveries (00:00-03:59 IST) account for 16.89% of post-launch order volume, showing meaningful demand but far lower scale than daytime.
- **Calculation Methodology:** Compute 100 * night_orders (00:00 inclusive to 04:00 exclusive IST) divided by all delivered orders since 2026-09-28 00:00 IST.
- **Assumptions:** Evaluated on delivered orders only over the 8 post-launch weeks (Weeks 9-16).

```sql
select
    count(*) as total_orders_since_launch,
    sum(case when is_night then 1 else 0 end) as night_orders_since_launch,
    sum(case when not is_night then 1 else 0 end) as day_orders_since_launch,
    round(100.0 * sum(case when is_night then 1 else 0 end) / count(*), 4) as night_order_share_pct
from orders_delivered
where since_launch = true
```

### Q4. What is the average order value (GMV) of night and day orders since launch?
- **Verified Answer:** Night: INR 475.08 | Day: INR 575.30
- **Business Interpretation:** Night baskets are smaller than daytime baskets by INR 100.22 (-17.4%), compressing gross margin per order.
- **Calculation Methodology:** Compute arithmetic mean of gross GMV per delivered order grouped by day_or_night since launch.
- **Assumptions:** Standard industry AOV uses gross GMV before discounts and refunds; net GMV per order is also reported alongside.

```sql
select
    day_or_night,
    count(*) as delivered_orders,
    round(avg(gmv), 2) as avg_order_value_gmv_inr,
    round(avg(net_gmv), 2) as avg_net_gmv_inr
from orders_delivered
where since_launch = true
group by day_or_night
order by day_or_night desc
```

### Q5. What is the on-time delivery percentage for night and day orders since launch?
- **Verified Answer:** Night: 80.31% | Day: 66.58%
- **Business Interpretation:** Night on-time SLA (80.31%) outperforms daytime (66.58%) due to lighter traffic, meaning logistics speed is not the cause of night losses.
- **Calculation Methodology:** Percentage of delivered orders where delivered_minutes <= promised_minutes since launch.
- **Assumptions:** Zero missing delivery times exist on delivered orders.

```sql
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
order by day_or_night desc
```

### Q6. What is the contribution margin per order for night and day orders since launch?
- **Verified Answer:** Night: INR -21.52/order | Day: INR 97.17/order
- **Business Interpretation:** Daytime operations generate INR 97.17 per order while night deliveries lose INR 21.52 per order (INR -631,513.43 total loss) due to lower AOV, free-delivery fee waivers, INR 58 rider cost, and INR 2,300/store-night fixed costs.
- **Calculation Methodology:** Sum Net Revenue = 0.22*(GMV - discount) + delivery_fee, subtract hourly rider cost, INR 7 packaging cost, and INR 2,300 per night-enabled store-night across all 896 store-nights (16 stores x 56 nights), then divide by orders.
- **Assumptions:** Follows cost_sheet.json Net Revenue definition; all 896 store-nights since launch are included in night fixed store costs (zero-order store-nights included via full calendar grid).

```sql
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
order by o.day_or_night desc
```

### Q7. Which city has the most negative contribution margin per night order?
- **Verified Answer:** Hyderabad (INR -52.14/night order)
- **Business Interpretation:** Hyderabad has the steepest night loss at INR -52.14 per order (total night loss INR -263,896.17) because fixed store-night costs spread over only 5,061 orders.
- **Calculation Methodology:** Compute city-level night variable CM minus (4 night-enabled stores x 56 nights x INR 2,300 = INR 515,200 per city), divided by city night orders.
- **Assumptions:** Each of the 4 cities has 4 night-enabled stores operating all 56 nights since launch.

```sql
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
order by night_cm_per_order_inr asc
```

### Q8. What percentage of customers with at least one night order placed two or more night orders?
- **Verified Answer:** 85.72% (7,687 / 8,968 night customers)
- **Business Interpretation:** Over two-thirds (85.72%) of night buyers reordered at night at least once, proving strong product-market fit among active night users despite poor unit economics.
- **Calculation Methodology:** Count distinct customers with >=2 delivered night orders since launch divided by distinct customers with >=1 delivered night order since launch.
- **Assumptions:** Measured across the 8-week post-launch window (2026-09-28 to 2026-11-22).

```sql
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
from customer_night_counts
```

### Q9. What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?
- **Verified Answer:** Night: 2.72% | Day: 1.81%
- **Business Interpretation:** Night refund rate (2.72% of GMV) is substantially higher than daytime (1.81%), further eroding net GMV and profitability.
- **Calculation Methodology:** Link each cleaned -R refund row to its parent delivered order, then compute 100 * SUM(refund_amount) / SUM(gmv) by parent day_or_night since launch.
- **Assumptions:** Refund rows are stamped +6 hours after the parent order, so linking via parent order_id is mandatory to avoid misclassifying night refunds as day refunds.

```sql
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
order by day_or_night desc
```

### Q10. How many duplicate order rows were removed?
- **Verified Answer:** 3,702 duplicate rows removed (3,685 non-test, 17 test)
- **Business Interpretation:** Dual ingestion between app and legacy_pos plus exact re-emissions created 3,702 duplicate order_id rows; removing them prevented ~1.1% revenue overstatement.
- **Calculation Methodology:** Deduplicate raw_orders by order_id after normalizing UTC->IST timestamps and city spellings (preferring 'app' source).
- **Assumptions:** All 3,702 duplicate order_id rows (3,461 delivered, 101 cancelled, 123 refund, 17 test) are 100% identical to their primary record once normalized.

```sql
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
where rn > 1
```

### Q11. How many raw rows have timestamps stamped in UTC?
- **Verified Answer:** 102,224 UTC rows (30.04% of 340,249 raw rows)
- **Business Interpretation:** Nearly one-third (30.04%) of raw records came from legacy_pos in UTC; converting them +05:30 to IST was critical to avoid misclassifying daytime orders into 00:00-03:59 IST.
- **Calculation Methodology:** Count raw rows where source_system='legacy_pos' (all ending in ISO-8601 'Z').
- **Assumptions:** Verified 1-to-1 correspondence between source_system='legacy_pos' and 'Z' suffix across all 340,249 raw rows.

```sql
select
    count(*) as total_raw_rows,
    sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) as utc_timestamp_rows,
    round(100.0 * sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) / count(*), 2) as utc_share_pct
from raw_orders
```

### Q12. What is the night order frequency per assigned user for treatment and control groups, and what is the percentage lift?
- **Verified Answer:** Free Delivery: 0.7467 | Control: 0.6501 | Lift: +14.85%
- **Business Interpretation:** Free delivery lifted cumulative night order frequency by +14.85% on an ITT basis, though weekly tracking shows the lift decayed from +36.6% in Week 9 to ~0% by Week 16.
- **Calculation Methodology:** Intention-to-treat (ITT): left-join post-launch night delivered order counts onto all 42,000 experiment_assignment users (zero-order users included as 0), compute group means and 100*(treat - ctrl)/ctrl.
- **Assumptions:** All 42,000 users were assigned on 2026-09-28; no user is excluded post-randomization.

```sql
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
order by experiment_group desc
```
