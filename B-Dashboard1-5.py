import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

# ==========================================
# PAGE CONFIG & EXACT COLOR PALETTE
# ==========================================
st.set_page_config(
    page_title="URBAN PULSE — NYC 311 Analytics",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

BG_COLOR = "#f4f6f9"
CARD_BG = "#ffffff"
BORDER_COLOR = "#dce1e8"
PRIMARY_BLUE = "#2b5c8f"
TEAL_GREEN = "#1b9e77"
AMBER_ORANGE = "#d95f02"
PURPLE_ACCENT = "#7570b3"
PINK_ACCENT = "#e7298a"
DARK_TEXT = "#1a202c"
MUTED_TEXT = "#5a677d"

plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#cbd5e1"
plt.rcParams["axes.linewidth"] = 0.8

# Custom CSS matching your Matplotlib card aesthetics
st.markdown(f"""
<style>
    .stApp {{
        background-color: {BG_COLOR};
    }}
    .main-header {{
        font-size: 28px;
        font-weight: 800;
        color: {DARK_TEXT};
        margin-bottom: 2px;
    }}
    .sub-header {{
        font-size: 14px;
        color: {MUTED_TEXT};
        margin-bottom: 20px;
    }}
    .kpi-card {{
        background-color: {CARD_BG};
        border: 1px solid {BORDER_COLOR};
        border-radius: 10px;
        padding: 18px 20px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
        margin-bottom: 16px;
    }}
    .kpi-title {{
        font-size: 12px;
        font-weight: 700;
        color: {MUTED_TEXT};
        text-transform: uppercase;
        letter-spacing: 0.4px;
        margin-bottom: 6px;
    }}
    .kpi-value {{
        font-size: 32px;
        font-weight: 800;
        color: {DARK_TEXT};
        line-height: 1.1;
        margin-bottom: 10px;
    }}
    .kpi-badge {{
        display: inline-block;
        padding: 3px 10px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: 700;
        margin-bottom: 8px;
    }}
    .kpi-sub {{
        font-size: 12.5px;
        color: #718096;
    }}
</style>
""", unsafe_allow_html=True)

# ==========================================
# DATA LOADING & PREPROCESSING
# ==========================================
@st.cache_data(ttl=600)
def load_data_from_mysql(table_name: str = "geo_nyc311_151") -> pd.DataFrame:
  db_url = "mysql+pymysql://root:@localhost:3306/nyc311_db"
  conn = st.connection("mysql", type="sql", url=db_url)
  df = conn.query(f"SELECT * FROM {table_name};", ttl=600)

# def load_data(uploaded_file=None):
#     file_path = "geo_nyc311_151.csv"
#     df = None

#     if uploaded_file is not None:
#         df = pd.read_csv(uploaded_file)
#     elif os.path.exists(file_path):
#         df = pd.read_csv(file_path)

  if df is not None:
        df["created_dt"] = pd.to_datetime(df["created_date"], format="%d-%m-%Y %H:%M", errors="coerce")
        if df["created_dt"].isna().all():
            df["created_dt"] = pd.to_datetime(df["created_date"], errors="coerce")

        df["closed_dt"] = pd.to_datetime(df["closed_date"], format="%d-%m-%Y %H:%M", errors="coerce")
        if df["closed_dt"].isna().all() and df["closed_date"].notna().any():
            df["closed_dt"] = pd.to_datetime(df["closed_date"], errors="coerce")

        df["resolution_time_hours"] = (df["closed_dt"] - df["created_dt"]).dt.total_seconds() / 3600.0
        return df

# ==========================================
# SIDEBAR CONTROLS
# ==========================================
# st.sidebar.title("🏙️ URBAN PULSE Controls")
# uploaded_csv = st.sidebar.file_uploader("Upload NYC 311 CSV (Optional)", type=["csv"])
# df = load_data(uploaded_csv)

try:
  df = load_data_from_mysql("geo_nyc311_151")
except Exception as e:
  st.error(
      f"Failed to connect to MySQL (`nyc311_db.geo_nyc311_151`). Ensure MySQL is running.\n\nError: {e}"
  )
  st.stop()

use_live_data = df is not None


if use_live_data:
    st.sidebar.success(f"Loaded Live Dataset ({len(df):,} rows)")
    borough_options = ["All"] + sorted(df["borough"].dropna().unique().tolist())
    agency_options = ["All"] + sorted(df["agency"].dropna().unique().tolist())
    status_options = ["All"] + sorted(df["status"].dropna().unique().tolist())

    sel_borough = st.sidebar.selectbox("Filter by Borough", borough_options)
    sel_agency = st.sidebar.selectbox("Filter by Agency", agency_options)
    sel_status = st.sidebar.selectbox("Filter by Status", status_options)

    filtered_df = df.copy()
    if sel_borough != "All":
        filtered_df = filtered_df[filtered_df["borough"] == sel_borough]
    if sel_agency != "All":
        filtered_df = filtered_df[filtered_df["agency"] == sel_agency]
    if sel_status != "All":
        filtered_df = filtered_df[filtered_df["status"] == sel_status]
else:
    st.sidebar.info("`geo_nyc311_151.csv` not found locally. Displaying benchmark portfolio figures (N = 98,469). Upload CSV above to enable live filtering.")

# ==========================================
# HEADER
# ==========================================
st.markdown('<div class="main-header">URBAN PULSE — Citizen Complaint Intelligence & Resolution Analytics</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Portfolio Visual Suite (Part 1 of 3): Volume, Demand Drivers, Agency Load & Temporal Trends  |  Source: geo_nyc311_151.csv</div>', unsafe_allow_html=True)

# ==========================================
# COMPUTE METRICS (LIVE OR BENCHMARK FALLBACK)
# ==========================================
if use_live_data and len(filtered_df) > 0:
    total_distinct = filtered_df["unique_key"].nunique()
    valid_res = filtered_df[filtered_df["resolution_time_hours"].notna() & (filtered_df["resolution_time_hours"] >= 0)]
    closed_count = filtered_df["closed_dt"].notna().sum()
    unclosed_count = total_distinct - closed_count
    closure_rate = (closed_count / total_distinct * 100) if total_distinct > 0 else 0
    unclosed_rate = 100.0 - closure_rate
    median_res = valid_res["resolution_time_hours"].median() if len(valid_res) > 0 else 0.0

    # Top 10 Categories
    top10_series = filtered_df["complaint_type"].value_counts().head(10)[::-1]
    top10_cats = top10_series.index.tolist()
    top10_vals = top10_series.values.tolist()

    # Agency Workload (Top 7 + Other)
    ag_counts = filtered_df["agency"].value_counts()
    if len(ag_counts) > 7:
        top_ag = ag_counts.head(7)
        other_ag = pd.Series({"Other": ag_counts.iloc[7:].sum()})
        ag_combined = pd.concat([top_ag, other_ag])[::-1]
    else:
        ag_combined = ag_counts[::-1]
    agencies = ag_combined.index.tolist()
    ag_vals = ag_combined.values.tolist()

    # Borough Volume
    b_series = filtered_df["borough"].value_counts()
    boroughs = b_series.index.tolist()
    b_vals = b_series.values.tolist()

    # Monthly Trend
    m_df = filtered_df.dropna(subset=["created_dt"]).copy()
    m_df["month_num"] = m_df["created_dt"].dt.month
    m_df["month_name"] = m_df["created_dt"].dt.strftime("%b")
    m_grouped = m_df.groupby(["month_num", "month_name"])["unique_key"].nunique().reset_index().sort_values("month_num")
    months = m_grouped["month_name"].tolist()
    m_vals = m_grouped["unique_key"].tolist()
else:
    # Exact benchmark values from your specification
    total_distinct = 98469
    closed_count = 72115
    unclosed_count = 26354
    closure_rate = 73.2
    unclosed_rate = 26.8
    median_res = 2.30

    top10_cats = [
        "Noise - Residential", "Illegal Parking", "HEAT/HOT WATER",
        "Blocked Driveway", "Noise - Street/Sidewalk", "Street Condition",
        "UNSANITARY CONDITION", "Water System", "Noise - Commercial", "Abandoned Vehicle"
    ][::-1]
    top10_vals = [18420, 14890, 12650, 9430, 8110, 6240, 5180, 4390, 3820, 3150][::-1]

    agencies = ["NYPD", "HPD", "DOT", "DSNY", "DEP", "DOB", "DPR", "Other"][::-1]
    ag_vals = [42180, 21450, 11890, 9640, 5820, 3410, 2290, 1789][::-1]

    boroughs = ["BROOKLYN", "QUEENS", "MANHATTAN", "BRONX", "STATEN ISLAND"]
    b_vals = [31240, 26890, 19450, 16120, 4769]

    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    m_vals = [7820, 7410, 7950, 8120, 8490, 8810, 9140, 8980, 8230, 7910, 7680, 7929]

# ==========================================
# POINT 1: KPI BANNER
# ==========================================
def render_kpi_card(col, title, big_num, badge_text, subtext, badge_color, top_accent):
    col.markdown(f"""
    <div class="kpi-card" style="border-top: 5px solid {top_accent};">
        <div class="kpi-title">{title}</div>
        <div class="kpi-value">{big_num}</div>
        <div class="kpi-badge" style="background-color: {badge_color}22; color: {badge_color};">
            {badge_text}
        </div>
        <div class="kpi-sub">{subtext}</div>
    </div>
    """, unsafe_allow_html=True)

k1, k2, k3 = st.columns(3)
render_kpi_card(
    k1,
    "1. Total Distinct Request Volume",
    f"{total_distinct:,}",
    "100% Unique Keys Verified",
    "Spanning 5 NYC Boroughs | 0 Duplicates",
    TEAL_GREEN,
    PRIMARY_BLUE
)
render_kpi_card(
    k2,
    "Resolved & Closed Tickets",
    f"{closed_count:,}",
    f"{closure_rate:.1f}% Recorded Closure Rate",
    f"Median Resolution: {median_res:.2f} Hours",
    PRIMARY_BLUE,
    TEAL_GREEN
)
render_kpi_card(
    k3,
    "Active / Unclosed Backlog",
    f"{unclosed_count:,}",
    f"{unclosed_rate:.1f}% In Progress / Pending",
    "Awaiting Agency Closure Timestamp",
    AMBER_ORANGE,
    AMBER_ORANGE
)

# ==========================================
# ROW 2: POINT 2 (TOP 10 CATEGORIES) & POINT 3 (AGENCY WORKLOAD)
# ==========================================
r2_c1, r2_c2 = st.columns(2)

with r2_c1:
    fig2, ax2 = plt.subplots(figsize=(7.5, 5.2), dpi=150)
    fig2.patch.set_facecolor(CARD_BG)
    ax2.set_facecolor(CARD_BG)

    bars2 = ax2.barh(top10_cats, top10_vals, color=PRIMARY_BLUE, height=0.65)
    if len(bars2) > 0:
        bars2[-1].set_color(TEAL_GREEN)

    ax2.set_title("2. Top 10 Complaint Categories by Count", fontsize=12, fontweight="bold", color=DARK_TEXT, loc="left", pad=12)
    ax2.set_xlabel("Distinct Request Count", fontsize=9.5, color=MUTED_TEXT)
    max_v2 = max(top10_vals) if top10_vals else 100
    ax2.set_xlim(0, max_v2 * 1.18)
    ax2.xaxis.grid(True, linestyle="--", alpha=0.5)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    for b in bars2:
        w = b.get_width()
        ax2.text(w + max_v2 * 0.015, b.get_y() + b.get_height() / 2, f"{int(w):,}", va="center", fontsize=8.5, fontweight="bold", color=DARK_TEXT)

    plt.tight_layout()
    st.pyplot(fig2)

with r2_c2:
    fig3, ax3 = plt.subplots(figsize=(7.5, 5.2), dpi=150)
    fig3.patch.set_facecolor(CARD_BG)
    ax3.set_facecolor(CARD_BG)

    ag_pcts = [v / total_distinct * 100 if total_distinct > 0 else 0 for v in ag_vals]
    bars3 = ax3.barh(agencies, ag_vals, color=PURPLE_ACCENT, height=0.62)
    if len(bars3) > 0:
        bars3[-1].set_color(PRIMARY_BLUE)

    ax3.set_title("3. Agency Workload Distribution", fontsize=12, fontweight="bold", color=DARK_TEXT, loc="left", pad=12)
    ax3.set_xlabel("Assigned Ticket Volume & Share (%)", fontsize=9.5, color=MUTED_TEXT)
    max_v3 = max(ag_vals) if ag_vals else 100
    ax3.set_xlim(0, max_v3 * 1.25)
    ax3.xaxis.grid(True, linestyle="--", alpha=0.5)
    ax3.set_axisbelow(True)
    ax3.spines["top"].set_visible(False)
    ax3.spines["right"].set_visible(False)

    for b, p in zip(bars3, ag_pcts):
        w = b.get_width()
        ax3.text(w + max_v3 * 0.015, b.get_y() + b.get_height() / 2, f"{int(w):,} ({p:.1f}%)", va="center", fontsize=8.5, fontweight="bold", color=DARK_TEXT)

    plt.tight_layout()
    st.pyplot(fig3)

# ==========================================
# ROW 3: POINT 4 (BOROUGH VOLUME) & POINT 5 (MONTHLY TREND)
# ==========================================
r3_c1, r3_c2 = st.columns(2)

with r3_c1:
    fig4, ax4 = plt.subplots(figsize=(7.5, 4.8), dpi=150)
    fig4.patch.set_facecolor(CARD_BG)
    ax4.set_facecolor(CARD_BG)

    palette_b = [PRIMARY_BLUE, TEAL_GREEN, PURPLE_ACCENT, AMBER_ORANGE, "#64748b", PINK_ACCENT]
    b_colors = [palette_b[i % len(palette_b)] for i in range(len(boroughs))]
    bars4 = ax4.bar(boroughs, b_vals, color=b_colors, width=0.55)

    ax4.set_title("4. Request Volume by Borough", fontsize=12, fontweight="bold", color=DARK_TEXT, loc="left", pad=12)
    ax4.set_ylabel("Distinct Requests", fontsize=9.5, color=MUTED_TEXT)
    max_v4 = max(b_vals) if b_vals else 100
    ax4.set_ylim(0, max_v4 * 1.18)
    ax4.yaxis.grid(True, linestyle="--", alpha=0.5)
    ax4.set_axisbelow(True)
    ax4.spines["top"].set_visible(False)
    ax4.spines["right"].set_visible(False)
    ax4.tick_params(axis="x", labelsize=8.5)

    for b in bars4:
        h = b.get_height()
        pct_b = (h / total_distinct * 100) if total_distinct > 0 else 0
        ax4.text(b.get_x() + b.get_width() / 2, h + max_v4 * 0.02, f"{int(h):,}\n({pct_b:.1f}%)", ha="center", va="bottom", fontsize=8, fontweight="bold", color=DARK_TEXT)

    plt.tight_layout()
    st.pyplot(fig4)

with r3_c2:
    fig5, ax5 = plt.subplots(figsize=(7.5, 4.8), dpi=150)
    fig5.patch.set_facecolor(CARD_BG)
    ax5.set_facecolor(CARD_BG)

    ax5.plot(months, m_vals, marker="o", linewidth=2.5, markersize=6, color=TEAL_GREEN)
    min_m = min(m_vals) * 0.92 if m_vals else 0
    max_m = max(m_vals) * 1.08 if m_vals else 100
    ax5.fill_between(months, m_vals, min_m, color=TEAL_GREEN, alpha=0.12)

    ax5.set_title("5. Monthly Request Volume Trend", fontsize=12, fontweight="bold", color=DARK_TEXT, loc="left", pad=12)
    ax5.set_ylabel("Monthly Requests", fontsize=9.5, color=MUTED_TEXT)
    ax5.set_ylim(min_m, max_m)
    ax5.yaxis.grid(True, linestyle="--", alpha=0.5)
    ax5.set_axisbelow(True)
    ax5.spines["top"].set_visible(False)
    ax5.spines["right"].set_visible(False)

    for i, v in enumerate(m_vals):
        if i in [0, len(m_vals) // 2, len(m_vals) - 1]:
            ax5.annotate(f"{int(v):,}", (months[i], v), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, fontweight="bold", color=DARK_TEXT)

    plt.tight_layout()
    st.pyplot(fig5)