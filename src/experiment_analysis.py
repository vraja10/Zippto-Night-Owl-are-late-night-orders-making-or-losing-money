"""Statistically rigorous A/B experiment analysis (ITT, randomization, bootstrap CI, novelty effect)."""

from typing import Dict, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DIR


def build_user_experiment_table(
    orders_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    experiment_df: pd.DataFrame,
) -> pd.DataFrame:
    """Construct user-level intention-to-treat (ITT) dataset across all 42,000 assigned users."""
    pre = (
        orders_df[~orders_df["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
        )
    )
    post_night = (
        orders_df[orders_df["since_launch"] & orders_df["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_refunds=("refund_amount", "sum"),
            night_var_cm=("variable_cm", "sum"),
        )
    )
    post_all = (
        orders_df[orders_df["since_launch"]]
        .groupby("customer_id", as_index=False)
        .agg(
            post_orders=("order_id", "count"),
            post_gmv=("gmv", "sum"),
            post_var_cm=("variable_cm", "sum"),
        )
    )

    u = (
        experiment_df.merge(customers_df[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
        .merge(pre, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
        .merge(post_all, on="customer_id", how="left")
    )
    num_cols = [
        "pre_orders", "pre_gmv",
        "night_orders", "night_gmv", "night_net_gmv", "night_refunds", "night_var_cm",
        "post_orders", "post_gmv", "post_var_cm",
    ]
    for col in num_cols:
        u[col] = u[col].fillna(0.0)
    u["night_converted"] = (u["night_orders"] > 0).astype(int)
    u["night_repeat"] = (u["night_orders"] >= 2).astype(int)
    return u


def check_randomization_balance(user_df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Run SRM check, city distribution chi-square test, and pre-experiment balance tests."""
    counts = user_df["experiment_group"].value_counts()
    n_treat = int(counts.get("free_delivery", 0))
    n_ctrl = int(counts.get("control", 0))
    n_tot = n_treat + n_ctrl

    # Sample Ratio Mismatch (50/50 expected split)
    srm_stat, srm_p = stats.chisquare([n_treat, n_ctrl], f_exp=[n_tot / 2.0, n_tot / 2.0])

    # City distribution chi-square
    city_ct = pd.crosstab(user_df["city"], user_df["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # Pre-experiment continuous balance (Weeks 1-8)
    treat = user_df[user_df["experiment_group"] == "free_delivery"]
    ctrl = user_df[user_df["experiment_group"] == "control"]

    balance_rows = []
    for metric, label in [("pre_orders", "Pre-Launch Orders / User (W1-W8)"), ("pre_gmv", "Pre-Launch GMV / User (INR)")]:
        t_vals = treat[metric].to_numpy()
        c_vals = ctrl[metric].to_numpy()
        t_stat, p_val = stats.ttest_ind(t_vals, c_vals, equal_var=False)
        pooled_sd = np.sqrt((np.var(t_vals, ddof=1) + np.var(c_vals, ddof=1)) / 2.0)
        smd = (np.mean(t_vals) - np.mean(c_vals)) / pooled_sd if pooled_sd > 0 else 0.0
        balance_rows.append({
            "check_name": label,
            "treatment_value": round(float(np.mean(t_vals)), 4),
            "control_value": round(float(np.mean(c_vals)), 4),
            "difference": round(float(np.mean(t_vals) - np.mean(c_vals)), 4),
            "smd": round(float(smd), 4),
            "test_used": "Welch t-test",
            "p_value": round(float(p_val), 4),
            "balanced_at_alpha_0_05": bool(p_val >= 0.05),
        })

    srm_df = pd.DataFrame([
        {
            "check_name": "Sample Ratio Mismatch (50/50 split)",
            "treatment_value": float(n_treat),
            "control_value": float(n_ctrl),
            "difference": float(n_treat - n_ctrl),
            "smd": round((n_treat / n_tot) - 0.5, 5),
            "test_used": "Chi-square goodness-of-fit",
            "p_value": round(float(srm_p), 4),
            "balanced_at_alpha_0_05": bool(srm_p >= 0.05),
        },
        {
            "check_name": "City Allocation Independence",
            "treatment_value": round(float(city_chi2), 4),
            "control_value": float(len(city_ct) - 1),
            "difference": 0.0,
            "smd": 0.0,
            "test_used": "Chi-square independence",
            "p_value": round(float(city_p), 4),
            "balanced_at_alpha_0_05": bool(city_p >= 0.05),
        },
        *balance_rows,
    ])

    city_dist = (
        pd.crosstab(user_df["city"], user_df["experiment_group"], normalize="columns")
        .mul(100)
        .round(2)
        .reset_index()
    )
    return {"balance_checks": srm_df, "city_distribution": city_dist}


def _bootstrap_mean_diff_ci(
    t_vals: np.ndarray,
    c_vals: np.ndarray,
    n_boot: int = 1500,
    seed: int = 42,
) -> Tuple[float, float]:
    """Compute vectorized user-level bootstrap 95% percentile CI for difference in means."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(t_vals), len(c_vals)
    diffs = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        t_sample = t_vals[rng.integers(0, n_t, size=n_t)]
        c_sample = c_vals[rng.integers(0, n_c, size=n_c)]
        diffs[i] = t_sample.mean() - c_sample.mean()
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float(lo), float(hi)


def compute_experiment_metrics(
    user_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    n_boot: int = 1500,
) -> pd.DataFrame:
    """Compute ITT, order-level, and conditional metrics with hypothesis tests, CIs, and effect sizes."""
    treat = user_df[user_df["experiment_group"] == "free_delivery"]
    ctrl = user_df[user_df["experiment_group"] == "control"]

    rows = []

    def add_continuous_itt(col: str, label: str, unit: str, hypothesis: str) -> None:
        t_v = treat[col].to_numpy(dtype=float)
        c_v = ctrl[col].to_numpy(dtype=float)
        m_t, m_c = float(t_v.mean()), float(c_v.mean())
        abs_diff = m_t - m_c
        rel_lift = 100.0 * abs_diff / m_c if m_c != 0 else 0.0
        _, p_val = stats.ttest_ind(t_v, c_v, equal_var=False)
        se_diff = np.sqrt(np.var(t_v, ddof=1) / len(t_v) + np.var(c_v, ddof=1) / len(c_v))
        ci_lo, ci_hi = abs_diff - 1.96 * se_diff, abs_diff + 1.96 * se_diff
        boot_lo, boot_hi = _bootstrap_mean_diff_ci(t_v, c_v, n_boot=n_boot, seed=42)
        pooled_sd = np.sqrt((np.var(t_v, ddof=1) + np.var(c_v, ddof=1)) / 2.0)
        cohens_d = abs_diff / pooled_sd if pooled_sd > 0 else 0.0
        rows.append({
            "metric": label,
            "analysis_basis": "ITT (42,000 assigned users)",
            "unit": unit,
            "hypothesis": hypothesis,
            "treatment_mean": round(m_t, 4),
            "control_mean": round(m_c, 4),
            "abs_diff": round(abs_diff, 4),
            "relative_lift_pct": round(rel_lift, 2),
            "ci95_low": round(ci_lo, 4),
            "ci95_high": round(ci_hi, 4),
            "boot_ci95_low": round(boot_lo, 4),
            "boot_ci95_high": round(boot_hi, 4),
            "test_method": "Welch t-test + Bootstrap",
            "p_value": float(p_val),
            "significant_0_05": bool(p_val < 0.05),
            "effect_size": round(float(cohens_d), 4),
        })

    def add_proportion_test(t_succ: int, t_n: int, c_succ: int, c_n: int, label: str, basis: str, hypothesis: str) -> None:
        p_t, p_c = t_succ / t_n, c_succ / c_n
        abs_diff = p_t - p_c
        rel_lift = 100.0 * abs_diff / p_c if p_c > 0 else 0.0
        chi2, p_val, _, _ = stats.chi2_contingency([[t_succ, t_n - t_succ], [c_succ, c_n - c_succ]], correction=False)
        se = np.sqrt(p_t * (1 - p_t) / t_n + p_c * (1 - p_c) / c_n)
        ci_lo, ci_hi = abs_diff - 1.96 * se, abs_diff + 1.96 * se
        # Cohen's h for proportions
        cohens_h = 2.0 * np.arcsin(np.sqrt(p_t)) - 2.0 * np.arcsin(np.sqrt(p_c))
        rows.append({
            "metric": label,
            "analysis_basis": basis,
            "unit": "proportion",
            "hypothesis": hypothesis,
            "treatment_mean": round(p_t, 4),
            "control_mean": round(p_c, 4),
            "abs_diff": round(abs_diff, 4),
            "relative_lift_pct": round(rel_lift, 2),
            "ci95_low": round(ci_lo, 4),
            "ci95_high": round(ci_hi, 4),
            "boot_ci95_low": round(ci_lo, 4),
            "boot_ci95_high": round(ci_hi, 4),
            "test_method": "Chi-square test (2x2)",
            "p_value": float(p_val),
            "significant_0_05": bool(p_val < 0.05),
            "effect_size": round(float(cohens_h), 4),
        })

    # 1. Night conversion rate (ITT)
    add_proportion_test(
        int(treat["night_converted"].sum()), len(treat),
        int(ctrl["night_converted"].sum()), len(ctrl),
        "Night Conversion Rate (>=1 night order)",
        "ITT (42,000 assigned users)",
        "H0: p_treat = p_ctrl; H1: p_treat != p_ctrl",
    )
    # 2. Night orders per assigned user (ITT)
    add_continuous_itt(
        "night_orders",
        "Night Orders per Assigned User",
        "orders/user",
        "H0: mu_treat = mu_ctrl; H1: mu_treat != mu_ctrl",
    )
    # 3. Overall post-launch orders per assigned user (ITT)
    add_continuous_itt(
        "post_orders",
        "Overall Post-Launch Orders per User",
        "orders/user",
        "H0: mu_treat = mu_ctrl; H1: mu_treat != mu_ctrl",
    )
    # 4. Night GMV per assigned user (ITT)
    add_continuous_itt(
        "night_gmv",
        "Night Gross GMV per Assigned User",
        "INR/user",
        "H0: mu_treat = mu_ctrl; H1: mu_treat != mu_ctrl",
    )
    # 5. Night variable contribution margin per assigned user (ITT)
    add_continuous_itt(
        "night_var_cm",
        "Night Variable CM per Assigned User",
        "INR/user",
        "H0: mu_treat = mu_ctrl; H1: mu_treat != mu_ctrl",
    )
    # 6. Night repeat rate (among night buyers)
    t_buyers = treat[treat["night_orders"] >= 1]
    c_buyers = ctrl[ctrl["night_orders"] >= 1]
    add_proportion_test(
        int((t_buyers["night_orders"] >= 2).sum()), len(t_buyers),
        int((c_buyers["night_orders"] >= 2).sum()), len(c_buyers),
        "Night Repeat Rate (2+ night orders among buyers)",
        "Conditional (Night buyers)",
        "H0: p_repeat_treat = p_repeat_ctrl",
    )

    # 7. Order-level Night AOV & Night Refund Rate
    night_orders = orders_df[orders_df["since_launch"] & orders_df["is_night"]]
    no_t = night_orders[night_orders["experiment_group"] == "free_delivery"]
    no_c = night_orders[night_orders["experiment_group"] == "control"]

    # Night AOV
    aov_t, aov_c = no_t["gmv"].to_numpy(), no_c["gmv"].to_numpy()
    _, aov_p = stats.ttest_ind(aov_t, aov_c, equal_var=False)
    aov_diff = float(aov_t.mean() - aov_c.mean())
    aov_se = np.sqrt(np.var(aov_t, ddof=1) / len(aov_t) + np.var(aov_c, ddof=1) / len(aov_c))
    aov_sd = np.sqrt((np.var(aov_t, ddof=1) + np.var(aov_c, ddof=1)) / 2.0)
    rows.append({
        "metric": "Night Average Order Value (AOV)",
        "analysis_basis": "Order-level (Night orders)",
        "unit": "INR/order",
        "hypothesis": "H0: AOV_treat = AOV_ctrl",
        "treatment_mean": round(float(aov_t.mean()), 2),
        "control_mean": round(float(aov_c.mean()), 2),
        "abs_diff": round(aov_diff, 2),
        "relative_lift_pct": round(100.0 * aov_diff / float(aov_c.mean()), 2),
        "ci95_low": round(aov_diff - 1.96 * aov_se, 2),
        "ci95_high": round(aov_diff + 1.96 * aov_se, 2),
        "boot_ci95_low": round(aov_diff - 1.96 * aov_se, 2),
        "boot_ci95_high": round(aov_diff + 1.96 * aov_se, 2),
        "test_method": "Welch t-test",
        "p_value": float(aov_p),
        "significant_0_05": bool(aov_p < 0.05),
        "effect_size": round(float(aov_diff / aov_sd), 4),
    })

    # Night Refunded Order Share & GMV Refund Rate
    add_proportion_test(
        int(no_t["is_refunded"].sum()), len(no_t),
        int(no_c["is_refunded"].sum()), len(no_c),
        "Night Order Refund Incidence (% orders refunded)",
        "Order-level (Night orders)",
        "H0: refund_share_treat = refund_share_ctrl",
    )

    # Order-level Night Variable CM per order
    v_t, v_c = no_t["variable_cm"].to_numpy(), no_c["variable_cm"].to_numpy()
    _, v_p = stats.ttest_ind(v_t, v_c, equal_var=False)
    v_diff = float(v_t.mean() - v_c.mean())
    v_se = np.sqrt(np.var(v_t, ddof=1) / len(v_t) + np.var(v_c, ddof=1) / len(v_c))
    v_sd = np.sqrt((np.var(v_t, ddof=1) + np.var(v_c, ddof=1)) / 2.0)
    rows.append({
        "metric": "Night Variable CM per Order",
        "analysis_basis": "Order-level (Night orders)",
        "unit": "INR/order",
        "hypothesis": "H0: CM_treat = CM_ctrl",
        "treatment_mean": round(float(v_t.mean()), 2),
        "control_mean": round(float(v_c.mean()), 2),
        "abs_diff": round(v_diff, 2),
        "relative_lift_pct": round(100.0 * v_diff / float(v_c.mean()), 2),
        "ci95_low": round(v_diff - 1.96 * v_se, 2),
        "ci95_high": round(v_diff + 1.96 * v_se, 2),
        "boot_ci95_low": round(v_diff - 1.96 * v_se, 2),
        "boot_ci95_high": round(v_diff + 1.96 * v_se, 2),
        "test_method": "Welch t-test",
        "p_value": float(v_p),
        "significant_0_05": bool(v_p < 0.05),
        "effect_size": round(float(v_diff / v_sd), 4),
    })

    return pd.DataFrame(rows)


def compute_weekly_novelty_analysis(
    orders_df: pd.DataFrame,
    experiment_df: pd.DataFrame,
) -> pd.DataFrame:
    """Track week-by-week (W9-W16) treatment vs control lift to quantify novelty decay."""
    n_treat = int((experiment_df["experiment_group"] == "free_delivery").sum())
    n_ctrl = int((experiment_df["experiment_group"] == "control").sum())

    night = orders_df[orders_df["since_launch"] & orders_df["is_night"]].copy()
    treat_users = experiment_df.loc[experiment_df["experiment_group"] == "free_delivery", ["customer_id"]]
    ctrl_users = experiment_df.loc[experiment_df["experiment_group"] == "control", ["customer_id"]]

    rows = []
    for wk in sorted(night["week_num"].unique()):
        wk_df = night[night["week_num"] == wk]
        t_counts = wk_df[wk_df["experiment_group"] == "free_delivery"].groupby("customer_id").size().rename("n")
        c_counts = wk_df[wk_df["experiment_group"] == "control"].groupby("customer_id").size().rename("n")

        t_vec = treat_users.merge(t_counts, on="customer_id", how="left")["n"].fillna(0).to_numpy(dtype=float)
        c_vec = ctrl_users.merge(c_counts, on="customer_id", how="left")["n"].fillna(0).to_numpy(dtype=float)

        m_t, m_c = float(t_vec.mean()), float(c_vec.mean())
        diff = m_t - m_c
        lift = 100.0 * diff / m_c if m_c > 0 else 0.0
        _, p_val = stats.ttest_ind(t_vec, c_vec, equal_var=False)
        se = np.sqrt(np.var(t_vec, ddof=1) / n_treat + np.var(c_vec, ddof=1) / n_ctrl)

        rows.append({
            "week_num": int(wk),
            "week_label": f"W{int(wk):02d}",
            "treatment_orders": int(t_vec.sum()),
            "control_orders": int(c_vec.sum()),
            "treatment_orders_per_user": round(m_t, 5),
            "control_orders_per_user": round(m_c, 5),
            "abs_diff": round(diff, 5),
            "relative_lift_pct": round(lift, 2),
            "lift_ci95_low_pct": round(100.0 * (diff - 1.96 * se) / m_c, 2),
            "lift_ci95_high_pct": round(100.0 * (diff + 1.96 * se) / m_c, 2),
            "p_value": round(float(p_val), 6),
            "significant_0_05": bool(p_val < 0.05),
        })

    return pd.DataFrame(rows)


def run_experiment_analysis(
    orders_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    experiment_df: pd.DataFrame,
    save_outputs: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Execute complete A/B test suite and save processed CSV outputs."""
    user_df = build_user_experiment_table(orders_df, customers_df, experiment_df)
    rand = check_randomization_balance(user_df)
    metrics_df = compute_experiment_metrics(user_df, orders_df)
    novelty_df = compute_weekly_novelty_analysis(orders_df, experiment_df)

    outputs = {
        "randomization": rand["balance_checks"],
        "city_distribution": rand["city_distribution"],
        "metrics": metrics_df,
        "weekly_novelty": novelty_df,
    }

    if save_outputs:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        for name, df in outputs.items():
            df.to_csv(PROCESSED_DIR / f"exp_{name}.csv", index=False)

    return outputs


if __name__ == "__main__":
    from src.data_loader import load_cleaned_tables

    t = load_cleaned_tables()
    out = run_experiment_analysis(t["orders_delivered"], t["customers"], t["experiment"], save_outputs=True)
    print("=== Randomization Checks ===")
    print(out["randomization"].to_string(index=False))
    print("\n=== Experiment Metrics ===")
    print(out["metrics"][["metric", "treatment_mean", "control_mean", "relative_lift_pct", "p_value", "significant_0_05"]].to_string(index=False))
    print("\n=== Weekly Novelty ===")
    print(out["weekly_novelty"].to_string(index=False))
