"""Page 10 — About Author & Why This Platform Matters."""

import streamlit as st

from dashboard.components.theme import render_kpi_card


AUTHOR_PROFILE = {
    "name": "RAJA V",
    "role": "Data Analyst (Gen AI)",
    "github_handle": "vraja10",
    "github_url": "https://github.com/vraja10",
    "repo_url": "https://github.com/vraja10/Zippto-Night-Owl-are-late-night-orders-making-or-losing-money",
    "focus": "Quick-Commerce Unit Economics, A/B Experimentation, DuckDB SQL & Decision Intelligence",
}


def render() -> None:
    """Render author profile, project motivation, and stakeholder value breakdown."""
    st.markdown(
        f"""
        <div class="hero-banner">
            <h2 style="margin:0;color:#F8FAFC;">About {AUTHOR_PROFILE['name']} &amp; Why This Platform Is Useful</h2>
            <p style="margin:6px 0 0 0;color:#CBD5E1;">
                Built by <strong>{AUTHOR_PROFILE['name']}</strong> ({AUTHOR_PROFILE['role']}) — turning 340,249 noisy quick-commerce rows into clear CFO &amp; Product decisions.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Author", AUTHOR_PROFILE["name"], AUTHOR_PROFILE["role"], "neu")
    with c2:
        render_kpi_card("GitHub Profile", f"@{AUTHOR_PROFILE['github_handle']}", "Public Portfolio & SQL Repo", "pos")
    with c3:
        render_kpi_card("Core Stack", "Python + DuckDB", "Pandas, SciPy, Plotly, Streamlit", "neu")
    with c4:
        render_kpi_card("Quality Assurance", "10 / 10 Pytest", "SQL vs Pandas cross-checked", "pos")

    col_left, col_right = st.columns([1.0, 1.35])

    with col_left:
        st.markdown("### About Me")
        st.markdown(
            f"""
            - **Name:** {AUTHOR_PROFILE['name']}
            - **Target Role:** {AUTHOR_PROFILE['role']}
            - **Specialization:** {AUTHOR_PROFILE['focus']}
            - **Technical Toolkit:** Python, DuckDB SQL, Pandas, NumPy, SciPy, Statsmodels, Scikit-learn, Plotly, Streamlit, Pytest, ReportLab
            - **GitHub Profile:** [{AUTHOR_PROFILE['github_url']}]({AUTHOR_PROFILE['github_url']})
            - **Project Repository:** [Zippto Night Owl Analytics]({AUTHOR_PROFILE['repo_url']})

            #### How I Approached This Project
            Instead of jumping straight to charts, I treated this like a real production analytics engagement:
            1. Audited raw ingestion first—catching **102,224 UTC timestamps**, **3,702 cross-system/exact duplicates**, **102,359 city spelling variants**, and a critical **+6 hour timestamp offset on all 10,005 refund rows**.
            2. Cross-checked every DuckDB SQL metric against independent Pandas logic and automated `pytest` assertions.
            3. Built an executive-ready platform that connects statistical testing directly to unit economics and store-level cash flow.
            """
        )

    with col_right:
        st.markdown("### Why This Dashboard Is Useful")
        st.markdown(
            """
            | Stakeholder | Question Solved | Real Business Impact |
            |---|---|---|
            | **CFO & Finance** | *Are 00:00–04:00 deliveries burning cash?* | Quantifies the **-INR 631.5K loss (-INR 21.52/order)** including all 896 store-nights and models break-even volume (**47.2 → 37.1 orders/store-night** when restoring the INR 25 fee). |
            | **Growth & Product** | *Did free delivery build a lasting habit?* | Separates hype from steady state: proves `+36.57%` W9 lift decayed to **`-0.03%` (p=0.994)** by W16 with zero conversion lift (`p=0.377`) and **`-31.0%` lower CM/user**. |
            | **City & Ops Leads** | *Which hubs should stay open?* | Exposes severe city split—**Bengaluru (`45.0` ord/store-night)** and **Mumbai (`40.1`)** become profitable immediately with paid delivery, while **Hyderabad (`22.6`)** & **Gurugram (`23.4`)** burn 83.8% of night cash. |
            | **Supply & Staffing** | *How many night orders should we staff for?* | Delivers a leak-free **4-week Holt-Winters forecast (3.05% WAPE)** projecting `14,157` orders (~506/night) with 80%/95% intervals. |
            | **Business Users** | *How can non-coders query the data?* | **Ask Night Owl** translates plain-English questions into validated read-only DuckDB SQL (`SELECT`/`WITH` only) with zero paid API dependency. |
            """
        )

    st.markdown(
        """
        <div class="insight-box">
            <strong>Takeaway for Reviewers:</strong> Every filter in the sidebar dynamically recomputes orders, GMV, unit margin, SLA, and city/store drill-downs from the cleaned Parquet layer—ensuring the numbers in the dashboard, DuckDB SQL queries, PDF CFO memo, and pytest suite match 100%.
        </div>
        """,
        unsafe_allow_html=True,
    )
