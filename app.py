from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Manual Mandi Arbitrage Dashboard",
    page_icon="🫑",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle pastel sage / butter styling
st.markdown(
    """
    <style>
        .stApp {
            background-color: #f6f8f5;
        }
        [data-testid="stSidebar"] {
            background-color: #e9efe6;
            border-right: 1px solid #d5e0d0;
        }
        .stButton > button {
            width: 100%;
            border-radius: 8px;
            border: 1px solid #c9d6c2;
            background-color: #ffffff;
            color: #2f3e2e;
            font-weight: 500;
            text-align: left;
            padding: 0.55rem 0.9rem;
        }
        .stButton > button:hover {
            border-color: #7a9a72;
            background-color: #fdf6e3;
        }
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #e1e8dd;
            border-radius: 10px;
            padding: 0.9rem 1rem;
        }
        .decision-banner {
            background-color: #fdf6e3;
            border-left: 5px solid #d4a359;
            padding: 1rem 1.2rem;
            border-radius: 8px;
            margin-bottom: 1rem;
            color: #3d3522;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_FILE = Path("manual_entries.csv")
COLUMNS = ["Date", "Price", "Mandi Name", "Location", "Grade/Variety"]
GRADE_OPTIONS = [
    f"{color} {grade}"
    for color in ["Green", "Yellow", "Red"]
    for grade in ["A", "B", "C"]
]


def load_entries() -> pd.DataFrame:
    if not DATA_FILE.exists():
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(DATA_FILE)
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = None
    if not df.empty:
        df["Price"] = pd.to_numeric(df["Price"], errors="coerce")
        df["Date"] = df["Date"].astype(str)
    return df[COLUMNS]


def save_entries(df: pd.DataFrame) -> None:
    df[COLUMNS].to_csv(DATA_FILE, index=False)


def build_7day_forecast(series_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build a simple 7-day trend forecast from daily average prices.
    Uses linear regression when >= 3 distinct dates exist, otherwise holds latest daily mean.
    """
    daily = (
        series_df.assign(_dt=pd.to_datetime(series_df["Date"], errors="coerce"))
        .dropna(subset=["_dt", "Price"])
        .groupby("_dt", as_index=False)["Price"]
        .mean()
        .sort_values("_dt")
        .reset_index(drop=True)
    )
    if daily.empty:
        return pd.DataFrame(columns=["Date", "Forecast_Price"])

    last_dt = daily["_dt"].iloc[-1]
    future_dates = [last_dt + timedelta(days=i) for i in range(1, 8)]

    if len(daily) >= 3:
        x = (daily["_dt"] - daily["_dt"].iloc[0]).dt.days.to_numpy(dtype=float)
        y = daily["Price"].to_numpy(dtype=float)
        slope, intercept = np.polyfit(x, y, 1)
        future_x = np.array([(d - daily["_dt"].iloc[0]).days for d in future_dates], dtype=float)
        preds = np.maximum(0.0, intercept + slope * future_x)
    else:
        last_val = float(daily["Price"].iloc[-1])
        preds = np.full(7, max(0.0, last_val), dtype=float)

    return pd.DataFrame(
        {
            "Date": [d.strftime("%Y-%m-%d") for d in future_dates],
            "Forecast_Price": np.round(preds, 2),
        }
    )


# --- Session Navigation ---
if "active_page" not in st.session_state:
    st.session_state.active_page = "Overall Decision"

df = load_entries()
locations = (
    sorted([str(x) for x in df["Location"].dropna().unique() if str(x).strip()])
    if not df.empty
    else []
)

# --- Sidebar Navigation, Adjustable Costs & Inventory ---
with st.sidebar:
    st.markdown("### 🫑 Mandi Dashboard")
    st.caption("Manual Price Entry & Arbitrage")
    st.divider()

    nav_items = [
        ("Overall Decision", "🧭 Overall Decision"),
        ("Price Trends & Forecast", "📈 Price Trends & Forecast"),
        ("Daily Chart", "📊 Daily Chart"),
        ("Add / Manage Entries", "➕ Add / Manage Entries"),
        ("All Records", "📋 All Records"),
    ]

    for page_key, label in nav_items:
        if st.button(label, key=f"nav_{page_key}"):
            st.session_state.active_page = page_key

    if locations:
        st.divider()
        st.caption("LOCATIONS")
        for loc in locations:
            if st.button(f"🚚 {loc}", key=f"nav_loc_{loc}"):
                st.session_state.active_page = f"LOC::{loc}"

    st.divider()
    st.caption("ADJUSTABLE COSTS (PER KG)")
    truck_freight = st.number_input(
        "Truck Freight (₹/kg)", min_value=0.0, value=2.50, step=0.25, format="%.2f"
    )
    packaging_cost = st.number_input(
        "Packaging Cost (₹/kg)", min_value=0.0, value=1.00, step=0.25, format="%.2f"
    )
    cold_storage_cost = st.number_input(
        "Cold Storage Cost (₹/kg)", min_value=0.0, value=0.75, step=0.25, format="%.2f"
    )
    total_cost_per_kg = truck_freight + packaging_cost + cold_storage_cost
    st.caption(f"Total Cost / kg: **₹{total_cost_per_kg:.2f}**")

    st.divider()
    st.caption("INVENTORY BY GRADE (KG)")
    inventory_kg = {}
    with st.expander("Enter kg per grade", expanded=False):
        for grade in GRADE_OPTIONS:
            inventory_kg[grade] = st.number_input(
                f"{grade} (kg)",
                min_value=0.0,
                value=0.0,
                step=10.0,
                format="%.1f",
                key=f"inv_{grade}",
            )
    total_inventory_kg = sum(inventory_kg.values())
    st.caption(f"Total Stock: **{total_inventory_kg:,.1f} kg**")

    st.divider()
    st.metric("Total Saved Entries", len(df))


def with_margins(data: pd.DataFrame) -> pd.DataFrame:
    out = data.copy()
    out["Total_Cost_Kg"] = total_cost_per_kg
    out["Net_Margin_Kg"] = out["Price"] - total_cost_per_kg
    return out


def build_location_summary(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty:
        return pd.DataFrame()
    valid = data.dropna(subset=["Price", "Location"]).copy()
    if valid.empty:
        return pd.DataFrame()
    latest = (
        valid.sort_values("Date")
        .groupby("Location", as_index=False)
        .tail(1)
        .rename(columns={"Date": "Latest Date", "Price": "Latest Price"})
    )
    stats = (
        valid.groupby("Location", as_index=False)["Price"]
        .agg(Avg_Price="mean", Min_Price="min", Max_Price="max", Entries="count")
    )
    summary = latest[
        ["Location", "Latest Date", "Mandi Name", "Grade/Variety", "Latest Price"]
    ].merge(stats, on="Location", how="left")
    summary["Total_Cost_Kg"] = total_cost_per_kg
    summary["Net_Margin_Kg"] = summary["Latest Price"] - total_cost_per_kg
    return summary.sort_values("Net_Margin_Kg", ascending=False).reset_index(drop=True)


active_page = st.session_state.active_page

# =========================
# 1. OVERALL DECISION
# =========================
if active_page == "Overall Decision":
    st.title("🧭 Overall Decision")
    st.caption(
        "Side-by-side comparison built from your manually entered prices and sidebar cost assumptions."
    )

    if df.empty:
        st.info(
            "No entries yet. Open **➕ Add / Manage Entries** from the sidebar to add your first mandi price."
        )
    else:
        summary = build_location_summary(df)

        if total_inventory_kg > 0:
            latest_by_grade = (
                df.dropna(subset=["Price", "Grade/Variety"])
                .sort_values("Date")
                .groupby("Grade/Variety")["Price"]
                .last()
            )
            est_net_value = sum(
                qty * (float(latest_by_grade[g]) - total_cost_per_kg)
                for g, qty in inventory_kg.items()
                if qty > 0 and g in latest_by_grade.index
            )
            st.caption(
                f"📦 Current stock: **{total_inventory_kg:,.1f} kg** across "
                f"{sum(1 for q in inventory_kg.values() if q > 0)} grade(s) "
                f"| Est. net value at latest prices: **₹{est_net_value:,.2f}**"
            )

        if len(summary) >= 2:
            best = summary.iloc[0]
            lowest = summary.iloc[-1]
            spread = best["Net_Margin_Kg"] - lowest["Net_Margin_Kg"]
            st.markdown(
                f"""
                <div class="decision-banner">
                    <strong>Top Net Margin:</strong> {best['Location']} ({best['Mandi Name']}) at
                    <strong>₹{best['Net_Margin_Kg']:.2f}/kg</strong> net (Price ₹{best['Latest Price']:.2f} on {best['Latest Date']})  | 
                    <strong>Lowest:</strong> {lowest['Location']} at <strong>₹{lowest['Net_Margin_Kg']:.2f}/kg</strong> net  | 
                    <strong>Net Spread:</strong> ₹{spread:.2f}/kg
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif len(summary) == 1:
            only = summary.iloc[0]
            st.info(
                f"Only **{only['Location']}** has data so far (Price ₹{only['Latest Price']:.2f}, "
                f"Net Margin ₹{only['Net_Margin_Kg']:.2f}/kg on {only['Latest Date']}). "
                "Add entries for another location to compare spreads."
            )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Locations Tracked", summary["Location"].nunique())
        c2.metric("Total Cost / kg", f"₹{total_cost_per_kg:.2f}")
        c3.metric("Best Net Margin / kg", f"₹{summary['Net_Margin_Kg'].max():.2f}")
        c4.metric(
            "Max Net Spread / kg",
            f"₹{(summary['Net_Margin_Kg'].max() - summary['Net_Margin_Kg'].min()):.2f}",
        )

        st.subheader("Latest Price & Net Margin by Location")
        st.dataframe(summary, use_container_width=True, hide_index=True)

        st.subheader("Latest Price vs. Net Margin Comparison")
        chart_df = summary.set_index("Location")[["Latest Price", "Net_Margin_Kg"]]
        st.bar_chart(chart_df)

# =========================
# 2. PRICE TRENDS & FORECAST
# =========================
elif active_page == "Price Trends & Forecast":
    st.title("📈 Price Trends & Forecast")
    st.caption(
        "All-data price trends, month-by-month increments, and a 7-day trend projection from your entered prices."
    )

    valid_df = df.dropna(subset=["Price", "Date"]).copy()
    valid_df["_dt"] = pd.to_datetime(valid_df["Date"], errors="coerce")
    valid_df = valid_df.dropna(subset=["_dt"]).copy()

    if valid_df.empty:
        st.info("No entries with valid dates and prices yet. Add records to view trends and forecasts.")
    else:
        # --- Section A: Overall Price Trends Across All Gathered Data ---
        st.subheader("Overall Price Trends (All Gathered Data)")
        t_col1, t_col2, t_col3 = st.columns(3)
        with t_col1:
            loc_choices = ["All Locations"] + sorted(valid_df["Location"].dropna().astype(str).unique().tolist())
            trend_loc = st.selectbox("Location", options=loc_choices, key="trend_loc")
        with t_col2:
            grade_choices = ["All Grades"] + sorted(valid_df["Grade/Variety"].dropna().astype(str).unique().tolist())
            trend_grade = st.selectbox("Grade/Variety", options=grade_choices, key="trend_grade")
        with t_col3:
            trend_group = st.selectbox(
                "Compare Lines By",
                options=["Overall Average", "Location", "Grade/Variety", "Mandi Name"],
                key="trend_group",
            )

        trend_sub = valid_df.copy()
        if trend_loc != "All Locations":
            trend_sub = trend_sub[trend_sub["Location"].astype(str) == trend_loc]
        if trend_grade != "All Grades":
            trend_sub = trend_sub[trend_sub["Grade/Variety"].astype(str) == trend_grade]

        if trend_sub.empty:
            st.warning("No records match those trend filters.")
        else:
            trend_sub["Date_Str"] = trend_sub["_dt"].dt.strftime("%Y-%m-%d")
            if trend_group == "Overall Average":
                overall_series = (
                    trend_sub.groupby("Date_Str")["Price"]
                    .mean()
                    .sort_index()
                    .rename("Avg Price (₹/kg)")
                )
                st.line_chart(overall_series)
            else:
                multi_series = (
                    trend_sub.groupby(["Date_Str", trend_group], as_index=False)["Price"]
                    .mean()
                    .pivot(index="Date_Str", columns=trend_group, values="Price")
                    .sort_index()
                )
                st.line_chart(multi_series)

        # --- Section B: Increments of Months ---
        st.divider()
        st.subheader("Monthly Increments")
        st.caption("Prices grouped by month (YYYY-MM) with month-over-month change.")

        month_df = valid_df.copy()
        if trend_loc != "All Locations":
            month_df = month_df[month_df["Location"].astype(str) == trend_loc]
        if trend_grade != "All Grades":
            month_df = month_df[month_df["Grade/Variety"].astype(str) == trend_grade]

        month_df["Month"] = month_df["_dt"].dt.to_period("M").astype(str)
        monthly_summary = (
            month_df.groupby("Month", as_index=False)["Price"]
            .agg(Avg_Price="mean", Min_Price="min", Max_Price="max", Entries="count")
            .sort_values("Month")
            .reset_index(drop=True)
        )
        monthly_summary["Avg_Price"] = monthly_summary["Avg_Price"].round(2)
        monthly_summary["MoM_Change"] = monthly_summary["Avg_Price"].diff().round(2)

        st.bar_chart(monthly_summary.set_index("Month")[["Avg_Price"]])
        st.dataframe(monthly_summary, use_container_width=True, hide_index=True)

        # --- Section C: Next 7-Day Forecast ---
        st.divider()
        st.subheader("Next 7-Day Trend Forecast")
        st.caption(
            "Simple statistical projection from recent daily averages (uses linear trend when at least 3 dates exist, or holds the latest daily average otherwise)."
        )

        f_col1, f_col2 = st.columns(2)
        with f_col1:
            fc_locs = sorted(valid_df["Location"].dropna().astype(str).unique().tolist())
            fc_loc = st.selectbox("Forecast Location", options=fc_locs, key="fc_loc")
        with f_col2:
            fc_grades = ["All Grades"] + sorted(
                valid_df[valid_df["Location"].astype(str) == fc_loc]["Grade/Variety"]
                .dropna()
                .astype(str)
                .unique()
                .tolist()
            )
            fc_grade = st.selectbox("Forecast Grade/Variety", options=fc_grades, key="fc_grade")

        fc_source = valid_df[valid_df["Location"].astype(str) == fc_loc].copy()
        if fc_grade != "All Grades":
            fc_source = fc_source[fc_source["Grade/Variety"].astype(str) == fc_grade]

        forecast_df = build_7day_forecast(fc_source)
        hist_daily = (
            fc_source.assign(Date=fc_source["_dt"].dt.strftime("%Y-%m-%d"))
            .groupby("Date", as_index=False)["Price"]
            .mean()
            .sort_values("Date")
        )

        if len(hist_daily) < 3:
            st.info(
                f"Only {len(hist_daily)} distinct date(s) logged for this selection—holding the latest daily mean across the next 7 days. Add more dates to fit a slope."
            )

        combined_chart = pd.concat(
            [
                hist_daily.rename(columns={"Price": "Actual_Price"}).set_index("Date"),
                forecast_df.set_index("Date"),
            ],
            axis=0,
        )
        st.line_chart(combined_chart)

        forecast_display = forecast_df.copy()
        forecast_display["Est_Net_Margin_Kg"] = (
            forecast_display["Forecast_Price"] - total_cost_per_kg
        ).round(2)
        st.dataframe(forecast_display, use_container_width=True, hide_index=True)

# =========================
# 3. DAILY CHART
# =========================
elif active_page == "Daily Chart":
    st.title("📊 Daily Chart")
    st.caption("Daily price comparison across your saved entries.")

    chart_source = df.dropna(subset=["Price", "Date", "Location"]).copy()
    if chart_source.empty:
        st.info("No entries yet. Add records with dates and prices to see the daily chart.")
    else:
        f1, f2, f3 = st.columns(3)
        with f1:
            all_dates = sorted(chart_source["Date"].astype(str).unique().tolist())
            selected_dates = st.multiselect(
                "Filter Dates",
                options=all_dates,
                default=all_dates[-7:] if len(all_dates) > 7 else all_dates,
                key="daily_tab_dates",
            )
        with f2:
            all_locs = sorted(chart_source["Location"].astype(str).unique().tolist())
            selected_locs = st.multiselect(
                "Filter Locations",
                options=all_locs,
                default=all_locs,
                key="daily_tab_locs",
            )
        with f3:
            group_by_col = st.selectbox(
                "Group Bars By",
                options=["Location", "Mandi Name", "Grade/Variety"],
                key="daily_tab_group",
            )

        filtered_daily = chart_source.copy()
        if selected_dates:
            filtered_daily = filtered_daily[
                filtered_daily["Date"].astype(str).isin(selected_dates)
            ]
        if selected_locs:
            filtered_daily = filtered_daily[
                filtered_daily["Location"].astype(str).isin(selected_locs)
            ]

        if filtered_daily.empty:
            st.warning("No entries match those chart filters.")
        else:
            daily_pivot = (
                filtered_daily.groupby(["Date", group_by_col], as_index=False)["Price"]
                .mean()
                .pivot(index="Date", columns=group_by_col, values="Price")
                .sort_index()
            )
            st.bar_chart(daily_pivot)
            st.dataframe(daily_pivot.reset_index(), use_container_width=True, hide_index=True)

# =========================
# 4. ADD / MANAGE ENTRIES
# =========================
elif active_page == "Add / Manage Entries":
    st.title("➕ Add / Manage Entries")
    st.caption("Record a new mandi price below. All fields are required.")

    with st.form("entry_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            entry_date = st.date_input("1. Date", value=date.today())
            price = st.number_input(
                "2. Price (₹/kg)", min_value=0.0, step=0.5, format="%.2f"
            )
            mandi_name = st.text_input("3. Mandi Name", placeholder="e.g. Kolar APMC")
        with col2:
            location = st.text_input("4. Location", placeholder="e.g. Bangalore")
            grade_variety = st.selectbox("5. Grade/Variety", options=GRADE_OPTIONS)

        submitted = st.form_submit_button("Save Entry", use_container_width=True)

    if submitted:
        if not mandi_name.strip() or not location.strip() or not grade_variety.strip():
            st.error("Please fill in Mandi Name, Location, and Grade/Variety.")
        elif price <= 0:
            st.error("Please enter a price greater than 0.")
        else:
            new_row = pd.DataFrame(
                [
                    {
                        "Date": str(entry_date),
                        "Price": float(price),
                        "Mandi Name": mandi_name.strip(),
                        "Location": location.strip(),
                        "Grade/Variety": grade_variety.strip(),
                    }
                ],
                columns=COLUMNS,
            )
            save_entries(pd.concat([df, new_row], ignore_index=True))
            st.success("Entry saved.")
            st.rerun()

    st.divider()
    st.subheader("Manage Existing Entries")
    if df.empty:
        st.info("No saved entries yet.")
    else:
        st.dataframe(with_margins(df), use_container_width=True, hide_index=True)
        if st.button("Clear All Entries"):
            save_entries(pd.DataFrame(columns=COLUMNS))
            st.rerun()

# =========================
# 5. ALL RECORDS
# =========================
elif active_page == "All Records":
    st.title("📋 All Records")
    if df.empty:
        st.info("No records saved yet.")
    else:
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            search = st.text_input("Filter by Mandi or Location", "")
        with f_col2:
            grade_filter = st.multiselect("Filter by Grade/Variety", options=GRADE_OPTIONS)

        work_df = with_margins(df).copy()
        if search.strip():
            q = search.strip().lower()
            work_df = work_df[
                work_df["Mandi Name"].astype(str).str.lower().str.contains(q)
                | work_df["Location"].astype(str).str.lower().str.contains(q)
            ]
        if grade_filter:
            work_df = work_df[work_df["Grade/Variety"].isin(grade_filter)]

        st.dataframe(work_df, use_container_width=True, hide_index=True)

        st.download_button(
            "Download CSV",
            data=work_df.to_csv(index=False).encode("utf-8"),
            file_name="manual_mandi_entries.csv",
            mime="text/csv",
        )

        st.divider()
        st.subheader("Edit or Delete an Entry")

        if work_df.empty:
            st.info("No matching entries to edit or delete.")
        else:
            row_options = work_df.index.tolist()

            def _format_row(idx: int) -> str:
                r = df.loc[idx]
                return (
                    f"#{idx + 1} | {r['Date']} — {r['Location']} ({r['Mandi Name']}) "
                    f"| {r['Grade/Variety']} | ₹{float(r['Price']):.2f}"
                )

            selected_idx = st.selectbox(
                "Select an entry",
                options=row_options,
                format_func=_format_row,
            )

            selected = df.loc[selected_idx]
            try:
                default_date = pd.to_datetime(selected["Date"]).date()
            except Exception:
                default_date = date.today()

            default_grade_idx = (
                GRADE_OPTIONS.index(selected["Grade/Variety"])
                if selected["Grade/Variety"] in GRADE_OPTIONS
                else 0
            )

            with st.form(f"edit_form_{selected_idx}"):
                col1, col2 = st.columns(2)
                with col1:
                    new_date = st.date_input("Date", value=default_date)
                    new_price = st.number_input(
                        "Price (₹/kg)",
                        min_value=0.0,
                        value=float(selected["Price"]),
                        step=0.5,
                        format="%.2f",
                    )
                    new_mandi = st.text_input("Mandi Name", value=str(selected["Mandi Name"]))
                with col2:
                    new_location = st.text_input("Location", value=str(selected["Location"]))
                    new_grade = st.selectbox(
                        "Grade/Variety",
                        options=GRADE_OPTIONS,
                        index=default_grade_idx,
                    )

                save_col, del_col = st.columns(2)
                with save_col:
                    update_btn = st.form_submit_button(
                        "💾 Save Changes", use_container_width=True
                    )
                with del_col:
                    delete_btn = st.form_submit_button(
                        "🗑️ Delete Entry", use_container_width=True
                    )

            if update_btn:
                if not new_mandi.strip() or not new_location.strip():
                    st.error("Mandi Name and Location cannot be empty.")
                elif new_price <= 0:
                    st.error("Price must be greater than 0.")
                else:
                    updated_df = df.copy()
                    updated_df.loc[selected_idx] = {
                        "Date": str(new_date),
                        "Price": float(new_price),
                        "Mandi Name": new_mandi.strip(),
                        "Location": new_location.strip(),
                        "Grade/Variety": new_grade,
                    }
                    save_entries(updated_df)
                    st.success("Entry updated.")
                    st.rerun()

            if delete_btn:
                updated_df = df.drop(index=selected_idx).reset_index(drop=True)
                save_entries(updated_df)
                st.success("Entry deleted.")
                st.rerun()

# =========================
# 6. INDIVIDUAL LOCATION VIEW
# =========================
elif active_page.startswith("LOC::"):
    loc_name = active_page.replace("LOC::", "", 1)
    st.title(f"🚚 {loc_name}")
    sub = with_margins(df[df["Location"] == loc_name]).sort_values(
        "Date", ascending=False
    )

    if sub.empty:
        st.info(f"No entries found for {loc_name}.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Latest Price", f"₹{sub.iloc[0]['Price']:.2f}")
        c2.metric("Latest Net Margin / kg", f"₹{sub.iloc[0]['Net_Margin_Kg']:.2f}")
        c3.metric("Average Net Margin / kg", f"₹{sub['Net_Margin_Kg'].mean():.2f}")

        st.subheader(f"Entries for {loc_name}")
        st.dataframe(sub, use_container_width=True, hide_index=True)

        st.subheader("Price & Net Margin Trend")
        trend = sub.sort_values("Date").groupby("Date")[["Price", "Net_Margin_Kg"]].mean()
        st.line_chart(trend)
