# Zippto Night Owl Analytics — Complete Executive Report & CFO Memo

**Project:** Zippto Night Owl (00:00–04:00 IST) | **Dataset:** `zippto_night_owl_v1.1` (16 Weeks: 03 Aug – 22 Nov 2026; Night Launch: 28 Sep 2026) | **Stack:** Python, DuckDB SQL, Pandas, SciPy, Statsmodels, Plotly, Streamlit

---

## Executive CFO Memorandum (1-Page Decision Summary)

**TO:** Chief Financial Officer | **FROM:** Data Analyst (Gen AI) | **SUBJECT:** Night Delivery Profitability & Free-Delivery Experiment Readout

### Executive Decision

**STOP free night delivery immediately and RESTRUCTURE Night Owl to Bengaluru and Mumbai only.** Do **not** expand night operations under the current model: Night Owl loses **INR 21.52 per order (-INR 631,513.43 total)** across 29,343 night orders in Weeks 9–16, compared to **+INR 97.17 per order** during daytime. Restoring the INR 25 night delivery fee cuts per-store-night break-even from **47.2 to 37.1 orders**, making Bengaluru (45.0 orders/store-night) and Mumbai (40.1) profitable immediately while pausing Hyderabad and Gurugram.

### Three Strongest Pieces of Evidence

1. **Negative Night Unit Economics:** Night orders generate INR 475.08 AOV (vs INR 575.30 day), incur INR 58/order rider cost (vs INR 34 day) + INR 7 packaging + INR 2,060,800 store-night fixed cost (`896` store-nights × INR 2,300), yielding **-INR 21.52/order** (or **-INR 24.36 to -INR 34.44/order** under refund-loss sensitivity).

2. **Free-Delivery Experiment Failed Commercially:** Pooled ITT lift of **+14.85%** (`0.7467` vs `0.6501` night orders/user, `p = 1.66e-10`) showed zero conversion gain (`21.53%` vs `21.18%`, `p = 0.377`), decayed via novelty from **+36.57% (W9)** down to **-0.03% (W16, `p = 0.994`)**, and reduced night variable CM per assigned user by **-30.96%** (`p = 5.5e-48`).

3. **Severe City Polarization:** **Hyderabad** (`-INR 52.14/order`, `22.59` orders/store-night) and **Gurugram** (`-INR 50.65/order`, `23.39`) drive **83.8%** of total night losses (`-INR 529.3K`), whereas **Bengaluru** (`-INR 1.77/order`, `44.96`) and **Mumbai** (`-INR 9.41/order`, `40.06`) are already above the 37.1 paid-delivery break-even.

### Strategic Decisions & Risks

- **Expand?** No | **Continue current model?** No | **Stop free delivery?** Yes | **Restrict cities?** Yes — pause Hyderabad & Gurugram; keep Bengaluru & Mumbai | **Optimize costs/pricing?** Yes — restore INR 25 fee and test INR 599 MOV free-delivery threshold.

- **Financial & Operational Risks:** Higher night refund rate (2.72% vs 1.81% day) could widen losses if spoiled inventory is written off 100%; removing free delivery may cause ~15% short-term repeat softening; rider availability at 00:00–04:00 must protect >75% SLA.

---

## M1. Data Quality & Cleaning Audit

Every raw record in `orders.csv` (`340,249` rows) was audited and reconciled with zero row loss:

| metric | value | notes |
| --- | --- | --- |
| Raw order rows (orders.csv) | 340249 | Total rows ingested from raw orders file before cleaning. |
| Raw UTC timestamp rows (legacy_pos) | 102224 | Rows stamped in ISO-8601 UTC ('Z') requiring +05:30 IST conversion. |
| Raw IST timestamp rows (app) | 238025 | Rows already stamped in IST. |
| City spelling corrections applied | 102359 | Standardized Bombay/mumbai->Mumbai, Bangalore/BLR/bengaluru->Bengaluru, Gurgaon/gurugram->Gurugram, Hyd/hyderabad->Hyderabad. |
| Exact identical raw duplicates | 1133 | Rows identical across all 15 raw columns before timestamp/city normalization. |
| Duplicate order_id rows removed (total) | 3702 | Total duplicate order_id rows across raw dataset after UTC->IST & city standardization (3,461 delivered + 101 cancelled + 123 refund + 17 test). |
| Duplicate order_id rows removed (non-test) | 3685 | Non-test duplicate order_id rows across delivered, cancelled, and refund statuses. |
| Test order rows removed (raw) | 917 | Rows flagged is_test=True (C_TEST_QA synthetic QA traffic). |
| Test orders removed (unique order_id) | 900 | Unique test order IDs excluded from analytics. |
| Refund rows identified (raw) | 10128 | Negative GMV refund transactions (-R suffix). |
| Refund transactions cleaned (unique) | 10005 | Deduplicated refund rows linked 100% to delivered parent orders. |
| Cancelled orders excluded (raw) | 8793 | Orders with status=CANCELLED excluded from delivered metrics. |
| Cancelled orders excluded (cleaned) | 8661 | Unique non-test cancelled orders excluded. |
| Invalid non-refund GMV <= 0 | 0 | Validated zero invalid positive-order GMV records. |
| Invalid discounts < 0 | 0 | Validated zero negative discount values. |
| Invalid delivery fees < 0 | 0 | Validated zero negative delivery fees. |
| Invalid refund GMV >= 0 | 0 | Validated all refund GMV rows are strictly negative. |
| Missing delivered_minutes on delivered | 0 | Validated zero missing delivery times on delivered orders. |
| Unmatched refund parent orders | 0 | Verified every refund maps to a valid delivered parent order. |
| Final cleaned delivered orders (16 weeks) | 316981 | Final analytical order table across Weeks 1-16. |
| Cleaned delivered day orders (since launch) | 144383 | Delivered orders placed 04:00-23:59 IST from 2026-09-28 onwards. |
| Cleaned delivered night orders (since launch) | 29343 | Delivered orders placed 00:00-03:59 IST from 2026-09-28 onwards. |
| Night store-nights evaluated (since launch) | 896 | 16 night-enabled stores x 56 launch nights. |

**Critical Discovery (Refund Timestamp Lag):** Every `-R` refund row (`10,005` unique rows) is stamped **exactly 6.0 hours after** its parent delivered order. Grouping refunds by their own `created_at` misclassifies 100% of night refunds into 06:00–09:59 IST (`0%` night refund rate). Linking `-R` rows to their parent `order_id` restores the true **2.72% night refund rate**.

---

## M2. Unit Economics & Break-Even Analysis

### Day vs Night P&L Since Launch

| day_or_night | orders | gross_gmv | discounts | net_revenue | rider_cost | packaging_cost | night_store_cost | contribution_margin | cm_per_order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Day | 144383 | 83063651.18 | 1693106.82 | 20067264.76 | 5026270.0 | 1010681.0 | 0.0 | 14030313.76 | 97.17 |
| Night | 29343 | 13940154.26 | 318078.94 | 3336581.57 | 1701894.0 | 205401.0 | 2060800.0 | -631513.43 | -21.52 |

### Unit Economics by Hour Band (IST)

| hour_band | orders | net_revenue | rider_cost | packaging_cost | night_store_cost | contribution_margin | cm_per_order |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 00:00-03:59 (Night) | 29343 | 3336581.57 | 1701894.0 | 205401.0 | 2060800.0 | -631513.43 | -21.52 |
| 04:00-07:59 (Early Morning) | 4329 | 603655.57 | 147186.0 | 30303.0 | 0.0 | 426166.57 | 98.44 |
| 08:00-11:59 (Morning) | 26216 | 3630302.75 | 891344.0 | 183512.0 | 0.0 | 2555446.75 | 97.48 |
| 12:00-15:59 (Afternoon) | 30504 | 4266858.23 | 1037136.0 | 213528.0 | 0.0 | 3016194.23 | 98.88 |
| 16:00-19:59 (Evening) | 43957 | 6087051.47 | 1494538.0 | 307699.0 | 0.0 | 4284814.47 | 97.48 |
| 20:00-23:59 (Late Evening) | 39377 | 5479396.74 | 1456066.0 | 275639.0 | 0.0 | 3747691.74 | 95.17 |

### Night Unit Economics by City (Including 224 Store-Nights per City)

| city | orders | store_nights | net_revenue | rider_cost | packaging_cost | night_store_cost | contribution_margin | cm_per_order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bengaluru | 10070 | 224 | 1151934.28 | 584060.0 | 70490.0 | 515200.0 | -17815.72 | -1.77 |
| Gurugram | 5239 | 224 | 590355.05 | 303862.0 | 36673.0 | 515200.0 | -265379.95 | -50.65 |
| Hyderabad | 5061 | 224 | 580268.83 | 293538.0 | 35427.0 | 515200.0 | -263896.17 | -52.14 |
| Mumbai | 8973 | 224 | 1014023.42 | 520434.0 | 62811.0 | 515200.0 | -84421.58 | -9.41 |

### Break-Even Volume per Store-Night (Fixed Cost = INR 2,300/night)

| scope | night_orders | store_nights | actual_orders_per_store_night | avg_variable_cm_current_inr | avg_variable_cm_paid_delivery_inr | breakeven_orders_current_per_sn | breakeven_orders_paid_deliv_per_sn | volume_gap_per_sn | volume_increase_needed_pct | total_cm_inr | cm_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall Night | 29343 | 896 | 32.75 | 48.71 | 61.99 | 47.2 | 37.1 | 14.5 | 44.2 | -631513.43 | -21.52 |
| Bengaluru | 10070 | 224 | 44.96 | 49.39 | 61.83 | 46.6 | 37.2 | 1.6 | 3.6 | -17815.72 | -1.77 |
| Gurugram | 5239 | 224 | 23.39 | 47.68 | 61.08 | 48.2 | 37.7 | 24.8 | 106.2 | -265379.95 | -50.65 |
| Hyderabad | 5061 | 224 | 22.59 | 49.65 | 63.28 | 46.3 | 36.3 | 23.7 | 105.0 | -263896.17 | -52.14 |
| Mumbai | 8973 | 224 | 40.06 | 48.01 | 61.93 | 47.9 | 37.1 | 7.9 | 19.6 | -84421.58 | -9.41 |

### Refund Accounting Sensitivity (Night Orders)

| accounting_basis | net_revenue_inr | total_costs_inr | contribution_margin_inr | cm_per_order_inr |
| --- | --- | --- | --- | --- |
| Cost Sheet Formula (0.22*(GMV-discount)+DeliveryFee) | 3336581.57 | 3968095.0 | -631513.43 | -21.52 |
| Net-GMV Margin Adjusted (0.22*(GMV-Refund-discount)+DeliveryFee) | 3253201.95 | 3968095.0 | -714893.05 | -24.36 |
| Full Refund Loss Charged to CM (NetRev - Full Refund) | 2957583.29 | 3968095.0 | -1010511.71 | -34.44 |

---

## M3. All 12 Business Questions (DuckDB SQL & Verified Answers)

| question_id | business_question | answer | business_interpretation |
| --- | --- | --- | --- |
| Q1 | How many delivered orders are there after cleaning across all 16 weeks? | 316,981 delivered orders | Across Weeks 1-16, Zippto fulfilled 316,981 valid customer-delivered orders after removing duplicates, QA test orders, cancellations, and refund rows. |
| Q2 | What is the net GMV (GMV minus refunds) by city since launch? Rank cities. | #1 Bengaluru: INR 32,123,771.74 \| #2 Mumbai: INR 29,164,027.49 \| #3 Gurugram: INR 17,017,372.66 \| #4 Hyderabad: INR 16,815,852.52 | Bengaluru leads Net GMV since launch at INR 32,123,771.74 across 58,749 orders, followed by Mumbai. |
| Q3 | What percentage of orders since launch are night orders? | 16.89% (29,343 / 173,726) | Midnight deliveries (00:00-03:59 IST) account for 16.89% of post-launch order volume, showing meaningful demand but far lower scale than daytime. |
| Q4 | What is the average order value (GMV) of night and day orders since launch? | Night: INR 475.08 \| Day: INR 575.30 | Night baskets are smaller than daytime baskets by INR 100.22 (-17.4%), compressing gross margin per order. |
| Q5 | What is the on-time delivery percentage for night and day orders since launch? | Night: 80.31% \| Day: 66.58% | Night on-time SLA (80.31%) outperforms daytime (66.58%) due to lighter traffic, meaning logistics speed is not the cause of night losses. |
| Q6 | What is the contribution margin per order for night and day orders since launch? | Night: INR -21.52/order \| Day: INR 97.17/order | Daytime operations generate INR 97.17 per order while night deliveries lose INR 21.52 per order (INR -631,513.43 total loss) due to lower AOV, free-delivery fee waivers, INR 58 rider cost, and INR 2,300/store-night fixed costs. |
| Q7 | Which city has the most negative contribution margin per night order? | Hyderabad (INR -52.14/night order) | Hyderabad has the steepest night loss at INR -52.14 per order (total night loss INR -263,896.17) because fixed store-night costs spread over only 5,061 orders. |
| Q8 | What percentage of customers with at least one night order placed two or more night orders? | 85.72% (7,687 / 8,968 night customers) | Over two-thirds (85.72%) of night buyers reordered at night at least once, proving strong product-market fit among active night users despite poor unit economics. |
| Q9 | What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch? | Night: 2.72% \| Day: 1.81% | Night refund rate (2.72% of GMV) is substantially higher than daytime (1.81%), further eroding net GMV and profitability. |
| Q10 | How many duplicate order rows were removed? | 3,702 duplicate rows removed (3,685 non-test, 17 test) | Dual ingestion between app and legacy_pos plus exact re-emissions created 3,702 duplicate order_id rows; removing them prevented ~1.1% revenue overstatement. |
| Q11 | How many raw rows have timestamps stamped in UTC? | 102,224 UTC rows (30.04% of 340,249 raw rows) | Nearly one-third (30.04%) of raw records came from legacy_pos in UTC; converting them +05:30 to IST was critical to avoid misclassifying daytime orders into 00:00-03:59 IST. |
| Q12 | What is the night order frequency per assigned user for treatment and control groups, and what is the percentage lift? | Free Delivery: 0.7467 \| Control: 0.6501 \| Lift: +14.85% | Free delivery lifted cumulative night order frequency by +14.85% on an ITT basis, though weekly tracking shows the lift decayed from +36.6% in Week 9 to ~0% by Week 16. |

### SQL Queries (Q1–Q12)

**Q1. How many delivered orders are there after cleaning across all 16 weeks?** — *316,981 delivered orders*
```sql
select
    count(*) as delivered_orders_16_weeks
from orders_delivered
```

**Q2. What is the net GMV (GMV minus refunds) by city since launch? Rank cities.** — *#1 Bengaluru: INR 32,123,771.74 | #2 Mumbai: INR 29,164,027.49 | #3 Gurugram: INR 17,017,372.66 | #4 Hyderabad: INR 16,815,852.52*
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

**Q3. What percentage of orders since launch are night orders?** — *16.89% (29,343 / 173,726)*
```sql
select
    count(*) as total_orders_since_launch,
    sum(case when is_night then 1 else 0 end) as night_orders_since_launch,
    sum(case when not is_night then 1 else 0 end) as day_orders_since_launch,
    round(100.0 * sum(case when is_night then 1 else 0 end) / count(*), 4) as night_order_share_pct
from orders_delivered
where since_launch = true
```

**Q4. What is the average order value (GMV) of night and day orders since launch?** — *Night: INR 475.08 | Day: INR 575.30*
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

**Q5. What is the on-time delivery percentage for night and day orders since launch?** — *Night: 80.31% | Day: 66.58%*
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

**Q6. What is the contribution margin per order for night and day orders since launch?** — *Night: INR -21.52/order | Day: INR 97.17/order*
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

**Q7. Which city has the most negative contribution margin per night order?** — *Hyderabad (INR -52.14/night order)*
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

**Q8. What percentage of customers with at least one night order placed two or more night orders?** — *85.72% (7,687 / 8,968 night customers)*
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

**Q9. What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?** — *Night: 2.72% | Day: 1.81%*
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

**Q10. How many duplicate order rows were removed?** — *3,702 duplicate rows removed (3,685 non-test, 17 test)*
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

**Q11. How many raw rows have timestamps stamped in UTC?** — *102,224 UTC rows (30.04% of 340,249 raw rows)*
```sql
select
    count(*) as total_raw_rows,
    sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) as utc_timestamp_rows,
    round(100.0 * sum(case when source_system = 'legacy_pos' or created_at like '%Z' then 1 else 0 end) / count(*), 2) as utc_share_pct
from raw_orders
```

**Q12. What is the night order frequency per assigned user for treatment and control groups, and what is the percentage lift?** — *Free Delivery: 0.7467 | Control: 0.6501 | Lift: +14.85%*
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

---

## M4. Free-Delivery A/B Experiment Readout

### Randomization & SRM Validation

| check_name | treatment_value | control_value | difference | smd | test_used | p_value | balanced_at_alpha_0_05 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sample Ratio Mismatch (50/50 split) | 21098.0 | 20902.0 | 196.0 | 0.00233 | Chi-square goodness-of-fit | 0.3389 | True |
| City Allocation Independence | 2.4062 | 3.0 | 0.0 | 0.0 | Chi-square independence | 0.4925 | True |
| Pre-Launch Orders / User (W1-W8) | 3.4076 | 3.4141 | -0.0065 | -0.0021 | Welch t-test | 0.8257 | True |
| Pre-Launch GMV / User (INR) | 1961.7794 | 1972.9106 | -11.1312 | -0.0061 | Welch t-test | 0.5337 | True |

### Intention-to-Treat & Order-Level Experiment Metrics (alpha = 0.05)

| metric | analysis_basis | treatment_mean | control_mean | relative_lift_pct | boot_ci95_low | boot_ci95_high | p_value | significant_0_05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Night Conversion Rate (>=1 night order) | ITT (42,000 assigned users) | 0.2153 | 0.2118 | 1.67 | -0.0043 | 0.0114 | 0.3772794577213917 | False |
| Night Orders per Assigned User | ITT (42,000 assigned users) | 0.7467 | 0.6501 | 14.85 | 0.0672 | 0.1263 | 1.6609750493178342e-10 | True |
| Overall Post-Launch Orders per User | ITT (42,000 assigned users) | 4.2006 | 4.0714 | 3.17 | 0.0616 | 0.1913 | 0.000115483729268 | True |
| Night Gross GMV per Assigned User | ITT (42,000 assigned users) | 355.0855 | 308.5141 | 15.1 | 32.5171 | 60.5356 | 3.473284514696809e-10 | True |
| Night Variable CM per Assigned User | ITT (42,000 assigned users) | 27.8211 | 40.2984 | -30.96 | -14.1488 | -10.8339 | 5.50278393640362e-48 | True |
| Night Repeat Rate (2+ night orders among buyers) | Conditional (Night buyers) | 0.8811 | 0.8326 | 5.83 | 0.0341 | 0.063 | 5.1535937988794124e-11 | True |
| Night Average Order Value (AOV) | Order-level (Night orders) | 475.54 | 474.54 | 0.21 | -4.19 | 6.18 | 0.7071809123366546 | False |
| Night Order Refund Incidence (% orders refunded) | Order-level (Night orders) | 0.0468 | 0.0456 | 2.84 | -0.0035 | 0.0061 | 0.5987806648232531 | False |
| Night Variable CM per Order | Order-level (Night orders) | 37.26 | 61.99 | -39.89 | -25.86 | -23.59 | 0.0 | True |

### Weekly Novelty Decay (Weeks 9–16)

| week_num | week_label | treatment_orders | control_orders | treatment_orders_per_user | control_orders_per_user | abs_diff | relative_lift_pct | lift_ci95_low_pct | lift_ci95_high_pct | p_value | significant_0_05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9 | W09 | 2287 | 1659 | 0.1084 | 0.07937 | 0.02903 | 36.57 | 28.02 | 45.13 | 0.0 | True |
| 10 | W10 | 2117 | 1649 | 0.10034 | 0.07889 | 0.02145 | 27.19 | 18.9 | 35.48 | 0.0 | True |
| 11 | W11 | 2012 | 1779 | 0.09536 | 0.08511 | 0.01025 | 12.05 | 4.29 | 19.8 | 0.002333 | True |
| 12 | W12 | 1908 | 1652 | 0.09044 | 0.07904 | 0.0114 | 14.42 | 6.47 | 22.38 | 0.000379 | True |
| 13 | W13 | 1863 | 1675 | 0.0883 | 0.08014 | 0.00817 | 10.19 | 2.31 | 18.07 | 0.011233 | True |
| 14 | W14 | 1934 | 1703 | 0.09167 | 0.08148 | 0.01019 | 12.51 | 4.68 | 20.34 | 0.001745 | True |
| 15 | W15 | 1856 | 1711 | 0.08797 | 0.08186 | 0.00611 | 7.47 | -0.37 | 15.31 | 0.061954 | False |
| 16 | W16 | 1777 | 1761 | 0.08423 | 0.08425 | -2e-05 | -0.03 | -7.5 | 7.44 | 0.993956 | False |

### Could the Experiment Result Be Wrong? (Methodological Risks)

1. **Shared Rider-Pool Spillover (SUTVA):** Both arms share 240 riders and 16 night stores; early-week treatment spikes (+36.6% in W9) could lightly affect control delivery times, though night SLA remained high at 80.3%.

2. **Novelty vs Steady State:** Pooled 8-week lift (+14.85%) overstates steady-state impact because lift decayed to -0.03% (p = 0.994) by Week 16.

3. **Zero-Inflated Skewness:** ~78.5% zero-order users verified via 1,500-resample user-level bootstrap 95% CIs (`[+0.067, +0.126]`).

---

## Bonus Analyses

### 1. Do Night Customers Order More During the Day?

| cohort | night_customers | non_night_customers | post_day_orders_night_cust | post_day_orders_non_night_cust | post_day_diff | post_day_p_value | pre_orders_night_cust | pre_orders_non_night_cust | pre_diff | pre_p_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| All Customers (42,000) | 8968 | 33032 | 3.4391 | 3.4373 | 0.0018 | 0.9602 | 3.4539 | 3.3991 | 0.0548 | 0.1302 |
| Full-Tenure Cohort (Signup <= 2026-08-03) | 8968 | 33032 | 3.4391 | 3.4373 | 0.0018 | 0.9602 | 3.4539 | 3.3991 | 0.0548 | 0.1302 |

After aligning all 42,000 customers on equal pre-launch (W1–W8) and post-launch (W9–W16) windows, night buyers placed **3.4391** post-launch daytime orders vs **3.4373** for non-night buyers (`p = 0.9602`)—no daytime halo effect.

### 2. Four-Week Night Demand Forecast (Holt-Winters ETS)

| model | train_days | test_days | mae | rmse | wape_pct |
| --- | --- | --- | --- | --- | --- |
| Holt-Winters ETS | 42 | 14 | 15.49 | 20.27 | 3.05 |
| 7-Day Moving Average | 42 | 14 | 17.54 | 24.71 | 3.46 |
| Seasonal Naive (t-7) | 42 | 14 | 19.36 | 27.33 | 3.81 |




| forecast_week | start_date | end_date | forecast_orders | ci80_low | ci80_high | ci95_low | ci95_high |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Forecast W1 | 2026-11-23 | 2026-11-29 | 3543.6 | 3355.3 | 3731.9 | 3255.6 | 3831.4 |
| Forecast W2 | 2026-11-30 | 2026-12-06 | 3539.9 | 3342.4 | 3737.4 | 3237.8 | 3841.7 |
| Forecast W3 | 2026-12-07 | 2026-12-13 | 3537.6 | 3331.3 | 3743.7 | 3222.1 | 3852.9 |
| Forecast W4 | 2026-12-14 | 2026-12-20 | 3536.1 | 3321.5 | 3750.7 | 3207.8 | 3864.4 |

### 3. Ask Night Owl Natural-Language SQL Assistant

Implemented in `src/ai_assistant.py` and `dashboard/pages/p8_ask_night_owl.py` with `sqlparse` single-statement read-only `SELECT`/`WITH` validation and zero-API-key execution against DuckDB.

---

## M7. AI Judgment Report

# AI Judgment & Validation Notes — Zippto Night Owl

## 1. Where I Used AI
- **Pipeline & Boilerplate Speedup**: Used AI to scaffold the modular `src/` package layout, Pandas/DuckDB data loaders, and Streamlit dark-theme CSS.
- **SQL Drafting**: Drafted initial lowercase DuckDB queries for `Q1`–`Q12`, store-night fixed cost joins, and the read-only templates in `src/ai_assistant.py`.
- **Statistical & Forecasting Wiring**: Accelerated SciPy hypothesis-test boilerplate, 1,500-resample bootstrap confidence intervals, and Holt-Winters backtesting.
- **Report Formatting**: Generated ReportLab table layouts and Matplotlib charts directly from the processed CSVs.

## 2. How I Checked Every Output
- **SQL vs Pandas Cross-Checks**: In `src/business_metrics.py` and `tests/test_metrics.py`, every headline figure (`316,981` delivered orders, `16.89%` night share, `-INR 21.52` night CM/order, `+14.85%` experiment lift) is computed independently in DuckDB SQL and in Pandas and asserted to match.
- **Row-Level Conservation**: Verified `316,981 (delivered) + 8,661 (cancelled) + 10,005 (refunds) + 900 (test) + 3,702 (duplicates) = 340,249` raw rows so no records silently vanished.
- **Automated Testing & UI Checks**: Ran 10 `pytest` unit/integration tests covering cleaning rules, zero-order store-night costs, ITT denominators (`42,000` users), and read-only SQL guardrails, plus Streamlit `AppTest` across all 10 dashboard pages.

## 3. Genuine AI Mistakes Caught During the Build
1. **The +6 Hour Refund Timestamp Trap (`0%` Night Refunds Bug)**:
   - *What went wrong*: When I first checked refund rates by grouping `REFUNDED` (`-R`) rows on their own `created_at` hour, the query reported **0 night refunds** even though 1,357 night orders had refunds.
   - *Why it happened*: Inspecting `(refund.created_at - parent.created_at)` showed every refund row in this dataset is stamped **exactly 6.0 hours after** its parent order. Night orders (`00:00–03:59`) got refunds stamped at `06:00–09:59`, while evening orders (`18:00–21:59`) got refunds stamped at `00:00–03:59` (`2,946` misclassified rows).
   - *How I fixed it*: Linked every `-R` row to its parent `order_id` in `src/data_cleaning.py`, inheriting `parent_is_night` and `parent_since_launch` to recover the true **2.72% night refund rate** vs **1.81% day**.
2. **DuckDB `BinderException` on Mixed Timestamps (`Q11`)**:
   - *What went wrong*: DuckDB's `read_csv_auto` inferred `created_at` on `raw_orders` as a timestamp type, causing `created_at LIKE '%Z'` in `Q11` to crash with a `BinderException`.
   - *How I fixed it*: Registered `raw_orders` with `all_varchar=true` in `src/validation.py` so raw ISO `'Z'` UTC strings and local IST strings can be audited cleanly before conversion.
3. **Missing `pandas` Import & Unwrapped PDF Tables**:
   - *What went wrong*: Early drafts of `p2_city_intelligence.py` and `p3_unit_economics.py` missed `import pandas as pd`, `p3` missed `day_or_night` on the hourly slice, and ReportLab `Table` cells overflowed column widths when passed plain strings instead of `Paragraph` objects.
   - *How I fixed it*: Added `import pandas as pd`, derived `day_or_night` on the hourly dataframe, wrapped all PDF table cells in `Paragraph(...)`, and visually inspected the rendered PDF pages.

## 4. Remaining Limitations
- All SKUs share a flat 22% gross margin assumption from `cost_sheet.json`—category-level margin optimization isn't possible without item-level COGS.
- If perishable refunded groceries are written off 100% rather than losing only the 22% margin, night CM worsens from `-INR 21.52` to `-INR 34.44/order` (shown explicitly in the sensitivity table).
- With 56 post-launch days, Holt-Winters captures weekly seasonality (`3.05%` WAPE) but cannot model multi-month or holiday cycles.

