-- ============================================================================
-- 04_experiment_analysis.sql
-- Zippto Night Owl Analytics — Free-Delivery A/B Experiment Queries
-- ============================================================================

-- 1. Intention-to-treat (ITT) user-level experiment summary
with user_orders as (
    select
        customer_id,
        sum(case when since_launch and is_night then 1 else 0 end) as night_orders,
        sum(case when since_launch then 1 else 0 end) as total_orders_post,
        sum(case when since_launch and is_night then gmv else 0.0 end) as night_gmv,
        sum(case when since_launch and is_night then net_revenue else 0.0 end) as night_net_rev,
        sum(case when since_launch and is_night then variable_cm else 0.0 end) as night_var_cm,
        sum(case when since_launch and is_night then refund_amount else 0.0 end) as night_refunds
    from orders_delivered
    group by customer_id
),
itt as (
    select
        e.customer_id,
        e.experiment_group,
        c.city,
        coalesce(u.night_orders, 0) as night_orders,
        coalesce(u.total_orders_post, 0) as total_orders_post,
        coalesce(u.night_gmv, 0.0) as night_gmv,
        coalesce(u.night_var_cm, 0.0) as night_var_cm,
        coalesce(u.night_refunds, 0.0) as night_refunds
    from experiment_assignment e
    join customers c on e.customer_id = c.customer_id
    left join user_orders u on e.customer_id = u.customer_id
)
select
    experiment_group,
    count(*) as assigned_users,
    sum(case when night_orders > 0 then 1 else 0 end) as converted_night_users,
    round(100.0 * avg(case when night_orders > 0 then 1.0 else 0.0 end), 2) as conversion_rate_pct,
    sum(night_orders) as total_night_orders,
    round(avg(night_orders * 1.0), 4) as night_orders_per_user,
    round(avg(total_orders_post * 1.0), 4) as overall_orders_per_user,
    round(avg(night_gmv), 2) as night_gmv_per_user_inr,
    round(avg(night_var_cm), 2) as night_var_cm_per_user_inr
from itt
group by experiment_group
order by experiment_group desc;

-- 2. Weekly night order lift (novelty decay tracking across Weeks 9-16)
with group_sizes as (
    select
        experiment_group,
        count(*) as assigned_users
    from experiment_assignment
    group by experiment_group
),
weekly_orders as (
    select
        week_num,
        experiment_group,
        count(*) as night_orders,
        round(sum(gmv), 2) as night_gmv,
        round(sum(variable_cm), 2) as night_variable_cm
    from orders_delivered
    where since_launch = true and is_night = true
    group by week_num, experiment_group
)
select
    w.week_num,
    w.experiment_group,
    w.night_orders,
    g.assigned_users,
    round(w.night_orders * 1.0 / g.assigned_users, 5) as night_orders_per_user,
    w.night_gmv,
    w.night_variable_cm
from weekly_orders w
join group_sizes g on w.experiment_group = g.experiment_group
order by w.week_num asc, w.experiment_group desc;
