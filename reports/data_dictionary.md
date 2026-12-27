# Data Dictionary — Zippto Night Owl Analytics

| Table | Column | Type | Description |
|---|---|---|---|
| `orders.csv (raw)` | `order_id` | `string` | Primary transaction ID; refund rows carry '-R' suffix linked to parent order. |
| `orders.csv (raw)` | `customer_id` | `string` | Foreign key to customers.csv / experiment_assignment.csv (test rows use C_TEST_QA). |
| `orders.csv (raw)` | `store_id` | `string` | Foreign key to stores.csv. |
| `orders.csv (raw)` | `rider_id` | `string` | Foreign key to riders.csv. |
| `orders.csv (raw)` | `city` | `string` | Raw city name with inconsistent spellings/aliases (Bombay, BLR, Gurgaon, Hyd, lowercase). |
| `orders.csv (raw)` | `created_at` | `string` | Mixed timestamps: IST local ('app') and ISO-8601 UTC 'Z' ('legacy_pos'). |
| `orders.csv (raw)` | `source_system` | `string` | 'app' (IST) or 'legacy_pos' (UTC). |
| `orders.csv (raw)` | `status` | `string` | DELIVERED, CANCELLED, or REFUNDED. |
| `orders.csv (raw)` | `gmv` | `float` | Gross Merchandise Value in INR (negative on REFUNDED rows). |
| `orders.csv (raw)` | `discount` | `float` | Promotional discount in INR. |
| `orders.csv (raw)` | `delivery_fee` | `float` | Customer-paid delivery fee (INR 15 day, INR 25 night control, INR 0 night free_delivery). |
| `orders.csv (raw)` | `promo_code` | `string` | Optional promo code (SAVE15, NIGHT15, or null). |
| `orders.csv (raw)` | `promised_minutes` | `int` | SLA promised delivery time in minutes. |
| `orders.csv (raw)` | `delivered_minutes` | `float` | Actual delivery duration in minutes (null on CANCELLED/REFUNDED). |
| `orders.csv (raw)` | `is_test` | `bool` | True for synthetic QA test orders (917 raw rows). |
| `customers.csv` | `customer_id / city / signup_date` | `string / date` | 42,000 registered customers across 4 canonical cities. |
| `stores.csv` | `store_id / city / night_enabled` | `string / bool` | 28 dark stores (7 per city; 4 per city = 16 night_enabled). |
| `riders.csv` | `rider_id / city` | `string` | 240 active delivery riders across 4 cities. |
| `experiment_assignment.csv` | `customer_id / experiment_group / assigned_at` | `string / date` | 50/50 user randomization into free_delivery (21,098) and control (20,902) on 2026-09-28. |
| `cost_rider_by_hour.csv` | `hour / rider_cost_per_order` | `int / float` | Hourly rider payout: INR 58 (00-03), INR 42 (04-05, 22-23), INR 34 (06-21). |
| `cost_sheet.json` | `gross_margin_on_goods / packaging / store_cost` | `float` | 22% gross margin on (GMV-discount), INR 7 packaging/order, INR 2,300/night-enabled store-night. |
| `orders_delivered.parquet` | `order_ts_ist / is_night / since_launch / net_gmv / variable_cm` | `derived` | Cleaned 316,981 delivered orders enriched with IST timestamps, parent-linked refunds, and unit economics. |
| `store_nights.parquet` | `store_id / order_date / night_orders / store_night_cost` | `derived` | Full 896 store-night grid (16 stores x 56 nights) guaranteeing inclusion of zero-order store-nights. |
