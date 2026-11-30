
import streamlit as st
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd
import io

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Urban Pulse - Part 2",
    page_icon="📊",
    layout="wide"
)

# ==========================================
# DATABASE CONNECTION
# ==========================================

@st.cache_data(ttl=600)
def load_data_from_mysql(table_name="geo_nyc311_151"):

    db_url = "mysql+pymysql://root:@localhost:3306/nyc311_db"

    conn = st.connection(
        "mysql",
        type="sql",
        url=db_url
    )

    df = conn.query(
        f"SELECT * FROM `{table_name}`",
        ttl=600
    )

    return df


# ==========================================
# LOAD DATA
# ==========================================

try:

    df = load_data_from_mysql()

    st.success(
        f"MySQL Database Connected Successfully! ({len(df):,} rows)"
    )

except Exception as e:

    st.error(f"Database connection error: {e}")
    st.stop()


# ==========================================
# DATA PREPROCESSING
# ==========================================

df.columns = df.columns.str.strip().str.lower()

for col in ["created_date", "closed_date"]:

    if col in df.columns:

        df[col] = pd.to_datetime(
            df[col],
            errors="coerce"
        )

# Calculate resolution duration
if "resolution_time_hours" not in df.columns:

    if "created_date" in df.columns and "closed_date" in df.columns:

        df["resolution_time_hours"] = (
            df["closed_date"] - df["created_date"]
        ).dt.total_seconds() / 3600

# ==========================================
# SIDEBAR FILTERS
# ==========================================

use_live_data = df is not None and not df.empty

if use_live_data:

    st.sidebar.success(
        f"Loaded Live Dataset ({len(df):,} rows)"
    )

    st.sidebar.header("Dashboard Filters")

    borough_options = ["All"] + sorted(
        df["borough"].dropna().astype(str).unique().tolist()
    )

    agency_options = ["All"] + sorted(
        df["agency"].dropna().astype(str).unique().tolist()
    )

    status_options = ["All"] + sorted(
        df["status"].dropna().astype(str).unique().tolist()
    )

    sel_borough = st.sidebar.selectbox(
        "Filter by Borough",
        borough_options
    )

    sel_agency = st.sidebar.selectbox(
        "Filter by Agency",
        agency_options
    )

    sel_status = st.sidebar.selectbox(
        "Filter by Status",
        status_options
    )

    # Apply all filters
    filtered_df = df.copy()

    if sel_borough != "All":

        filtered_df = filtered_df[
            filtered_df["borough"].astype(str) == sel_borough
        ]

    if sel_agency != "All":

        filtered_df = filtered_df[
            filtered_df["agency"].astype(str) == sel_agency
        ]

    if sel_status != "All":

        filtered_df = filtered_df[
            filtered_df["status"].astype(str) == sel_status
        ]

    st.sidebar.metric(
        "Filtered Records",
        f"{len(filtered_df):,}"
    )

else:

    st.sidebar.info("No live dataset available.")

    filtered_df = pd.DataFrame()


# ==========================================
# FILTERED DATA PREPROCESSING
# ==========================================

if "resolution_time_hours" in filtered_df.columns:

    filtered_df["resolution_time_hours"] = pd.to_numeric(
        filtered_df["resolution_time_hours"],
        errors="coerce"
    )

    valid_df = filtered_df[
        filtered_df["resolution_time_hours"].notna() &
        (filtered_df["resolution_time_hours"] >= 0)
    ].copy()

else:

    valid_df = pd.DataFrame()


# ==========================================
# COLOR PALETTE
# ==========================================

BG_COLOR = '#f4f6f9'
CARD_BG = '#ffffff'
BORDER_COLOR = '#dce1e8'
PRIMARY_BLUE = '#2b5c8f'
TEAL_GREEN = '#1b9e77'
AMBER_ORANGE = '#d95f02'
PURPLE_ACCENT = '#7570b3'
PINK_ACCENT = '#e7298a'
DARK_TEXT = '#1a202c'
MUTED_TEXT = '#5a677d'

sns.set_style("whitegrid")


# ==========================================
# DASHBOARD HEADER
# ==========================================

st.markdown(
    f"""
    <div style="
        background-color:{CARD_BG};
        padding:20px;
        border-radius:12px;
        border:1px solid {BORDER_COLOR};
    ">
        <h1 style="color:{DARK_TEXT}; margin:0;">
        URBAN PULSE — Citizen Complaint Intelligence & Resolution Analytics
        </h1>
        <p style="color:{MUTED_TEXT}; margin-top:8px;">
        Portfolio Visual Suite (Part 2 of 3):
        Temporal Heatmap, Status Mix & Resolution SLA Benchmarks
        </p>
    </div>
    """,
    unsafe_allow_html=True
)

st.write("")

# ==========================================
# FILTER SUMMARY
# ==========================================

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Total Records", f"{len(df):,}")

with col2:
    st.metric("Filtered Records", f"{len(filtered_df):,}")

with col3:
    st.metric("Valid Resolution Records", f"{len(valid_df):,}")

if filtered_df.empty:
    st.warning("No records match the selected filters.")
    st.stop()


# ==========================================
# DASHBOARD FIGURE
# ==========================================

fig = plt.figure(figsize=(16, 15), dpi=150)

fig.patch.set_facecolor(BG_COLOR)

fig.text(
    0.03, 0.965,
    "URBAN PULSE — Citizen Complaint Intelligence & Resolution Analytics",
    fontsize=18,
    fontweight='bold',
    color=DARK_TEXT
)

fig.text(
    0.03, 0.945,
    "Portfolio Visual Suite (Part 2 of 3): Temporal Heatmap, Status Mix & Resolution SLA Benchmarks",
    fontsize=10,
    color=MUTED_TEXT
)

gs2 = fig.add_gridspec(
    3, 2,
    height_ratios=[1.15, 0.95, 1.25],
    hspace=0.40,
    wspace=0.30,
    left=0.04,
    right=0.96,
    top=0.91,
    bottom=0.05
)


# ==========================================
# POINT 6: DEMAND BY WEEKDAY AND HOUR
# ==========================================

ax6 = fig.add_subplot(gs2[0, :])
ax6.set_facecolor(CARD_BG)

if "created_date" in filtered_df.columns:

    time_df = filtered_df.dropna(
        subset=["created_date"]
    ).copy()

    time_df["Day"] = time_df["created_date"].dt.dayofweek
    time_df["Hour"] = time_df["created_date"].dt.hour

    heatmap_data = (
        time_df.pivot_table(
            index="Day",
            columns="Hour",
            values="created_date",
            aggfunc="count"
        )
        .reindex(
            index=range(7),
            columns=range(24)
        )
        .fillna(0)
    )

    days = [
        "Mon", "Tue", "Wed",
        "Thu", "Fri", "Sat", "Sun"
    ]

    sns.heatmap(
        heatmap_data,
        ax=ax6,
        cmap="YlGnBu",
        cbar_kws={
            "label": "Complaint Count",
            "pad": 0.015
        },
        linewidths=0.5,
        linecolor="#f1f5f9"
    )

    ax6.set_yticklabels(
        days,
        rotation=0,
        fontsize=9.5,
        fontweight="bold",
        color=DARK_TEXT
    )

    ax6.set_xticklabels(
        [f"{h:02d}:00" for h in range(24)],
        fontsize=8.5,
        color=DARK_TEXT
    )

    ax6.set_title(
        "6. Demand Intensity by Weekday and Hour of Day",
        fontsize=11.5,
        fontweight="bold",
        color=DARK_TEXT,
        loc="left",
        pad=10
    )

    ax6.set_xlabel(
        "Hour of Day (24-Hour Clock)",
        fontsize=9,
        color=MUTED_TEXT
    )

else:

    ax6.text(
        0.5, 0.5,
        "created_date column unavailable",
        ha="center",
        va="center"
    )


# ==========================================
# POINT 7: REQUEST STATUS DISTRIBUTION
# ==========================================

ax7 = fig.add_subplot(gs2[1, 0])
ax7.set_facecolor(CARD_BG)

if "status" in filtered_df.columns:

    status_counts = (
        filtered_df["status"]
        .fillna("Unknown")
        .value_counts()
    )

    st_cols = [
        TEAL_GREEN,
        PRIMARY_BLUE,
        AMBER_ORANGE,
        PURPLE_ACCENT,
        "#94a3b8"
    ]

    bars7 = ax7.bar(
        status_counts.index.astype(str),
        status_counts.values,
        color=[
            st_cols[i % len(st_cols)]
            for i in range(len(status_counts))
        ],
        width=0.52
    )

    total = status_counts.sum()

    ax7.set_title(
        "7. Distribution of Recorded Request Statuses",
        fontsize=11.5,
        fontweight="bold",
        color=DARK_TEXT,
        loc="left",
        pad=10
    )

    ax7.set_ylabel(
        "Ticket Count",
        fontsize=9,
        color=MUTED_TEXT
    )

    ax7.tick_params(
        axis="x",
        rotation=30,
        labelsize=8
    )

    for b in bars7:

        h = b.get_height()

        ax7.text(
            b.get_x() + b.get_width()/2,
            h,
            f"{int(h):,}\n({h/total*100:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
            color=DARK_TEXT
        )

    ax7.spines["top"].set_visible(False)
    ax7.spines["right"].set_visible(False)

    ax7.yaxis.grid(
        True,
        linestyle="--",
        alpha=0.5
    )

    ax7.set_axisbelow(True)

else:

    ax7.text(
        0.5, 0.5,
        "status column unavailable",
        ha="center",
        va="center"
    )


# ==========================================
# POINT 8: DESCRIPTIVE STATISTICS
# ==========================================

ax8 = fig.add_subplot(gs2[1, 1])
ax8.set_facecolor(CARD_BG)
ax8.axis("off")

ax8.set_title(
    "8. Descriptive Statistics: Valid Resolution Duration",
    fontsize=11.5,
    fontweight="bold",
    color=DARK_TEXT,
    loc="left",
    pad=10
)

if not valid_df.empty:

    stats = valid_df[
        "resolution_time_hours"
    ].describe()

    q1 = valid_df[
        "resolution_time_hours"
    ].quantile(0.25)

    q3 = valid_df[
        "resolution_time_hours"
    ].quantile(0.75)

    median = stats["50%"]

    iqr = q3 - q1

    ax8.add_patch(
        patches.FancyBboxPatch(
            (0.02, 0.05),
            0.96,
            0.88,
            boxstyle="round,pad=0.02,rounding_size=0.04",
            facecolor=CARD_BG,
            edgecolor=BORDER_COLOR,
            linewidth=1.1,
            transform=ax8.transAxes
        )
    )

    stats_items = [
        ("MEAN (AVG)", f"{stats['mean']:.2f} hrs", PRIMARY_BLUE, 0.14),
        ("MEDIAN (P50)", f"{median:.2f} hrs", TEAL_GREEN, 0.38),
        ("STD DEV", f"{stats['std']:.2f} hrs", PURPLE_ACCENT, 0.62),
        ("IQR (Q3-Q1)", f"{iqr:.2f} hrs", AMBER_ORANGE, 0.86)
    ]

    for lbl, val, col, xpos in stats_items:

        ax8.text(
            xpos, 0.72, lbl,
            ha="center",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color=MUTED_TEXT,
            transform=ax8.transAxes
        )

        ax8.text(
            xpos, 0.54, val,
            ha="center",
            va="center",
            fontsize=12,
            fontweight="bold",
            color=col,
            transform=ax8.transAxes
        )

    ax8.plot(
        [0.10, 0.90],
        [0.26, 0.26],
        color="#cbd5e1",
        linewidth=4,
        transform=ax8.transAxes
    )

    markers = [
        (0.10, f"Min\n{stats['min']:.2f}h"),
        (0.30, f"Q1\n{q1:.2f}h"),
        (0.50, f"Median\n{median:.2f}h"),
        (0.70, f"Q3\n{q3:.2f}h"),
        (0.90, f"Max\n{stats['max']:.2f}h")
    ]

    for mx, mtxt in markers:

        ax8.scatter(
            [mx], [0.26],
            color=DARK_TEXT,
            s=35,
            zorder=5,
            transform=ax8.transAxes
        )

        ax8.text(
            mx, 0.13, mtxt,
            ha="center",
            va="center",
            fontsize=7.5,
            fontweight="bold",
            color=DARK_TEXT,
            transform=ax8.transAxes
        )

else:

    ax8.text(
        0.5, 0.5,
        "Resolution duration data unavailable",
        ha="center",
        va="center"
    )


# ==========================================
# POINT 9: MEDIAN BY COMPLAINT CATEGORY
# ==========================================

ax9 = fig.add_subplot(gs2[2, 0])
ax9.set_facecolor(CARD_BG)

if (
    not valid_df.empty
    and "complaint_type" in valid_df.columns
):

    med_cat = (
        valid_df.groupby(
            "complaint_type"
        )["resolution_time_hours"]
        .median()
        .sort_values(ascending=False)
        .head(10)
        .sort_values()
    )

    bars9 = ax9.barh(
        med_cat.index.astype(str),
        med_cat.values,
        color=AMBER_ORANGE,
        height=0.62
    )

    for b in bars9:

        w = b.get_width()

        if w < 5:
            b.set_color(TEAL_GREEN)

        elif w < 20:
            b.set_color(PRIMARY_BLUE)

        ax9.text(
            w + max(med_cat.max() * 0.015, 0.1),
            b.get_y() + b.get_height()/2,
            f"{w:.1f} hrs",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color=DARK_TEXT
        )

    ax9.set_title(
        "9. Median Resolution Duration by Complaint Category (Hours)",
        fontsize=11,
        fontweight="bold",
        color=DARK_TEXT,
        loc="left",
        pad=10
    )

    ax9.set_xlabel(
        "Median Duration (Hours)",
        fontsize=9,
        color=MUTED_TEXT
    )

    ax9.xaxis.grid(
        True,
        linestyle="--",
        alpha=0.5
    )

    ax9.set_axisbelow(True)

    ax9.spines["top"].set_visible(False)
    ax9.spines["right"].set_visible(False)

else:

    ax9.text(
        0.5, 0.5,
        "Complaint category data unavailable",
        ha="center",
        va="center"
    )


# ==========================================
# POINT 10: MEDIAN BY AGENCY
# ==========================================

ax10 = fig.add_subplot(gs2[2, 1])
ax10.set_facecolor(CARD_BG)

if (
    not valid_df.empty
    and "agency" in valid_df.columns
):

    med_ag = (
        valid_df.groupby(
            "agency"
        )["resolution_time_hours"]
        .median()
        .sort_values(ascending=False)
        .head(7)
        .sort_values()
    )

    bars10 = ax10.barh(
        med_ag.index.astype(str),
        med_ag.values,
        color=PRIMARY_BLUE,
        height=0.58
    )

    if len(bars10) > 0:

        bars10[-1].set_color(AMBER_ORANGE)
        bars10[0].set_color(TEAL_GREEN)

    for b in bars10:

        w = b.get_width()

        ax10.text(
            w + max(med_ag.max() * 0.02, 0.1),
            b.get_y() + b.get_height()/2,
            f"{w:.1f} hrs",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color=DARK_TEXT
        )

    ax10.set_title(
        "10. Median Resolution Duration by Agency (Hours)",
        fontsize=11.5,
        fontweight="bold",
        color=DARK_TEXT,
        loc="left",
        pad=10
    )

    ax10.set_xlabel(
        "Median Resolution Duration (Hours)",
        fontsize=9,
        color=MUTED_TEXT
    )

    ax10.xaxis.grid(
        True,
        linestyle="--",
        alpha=0.5
    )

    ax10.set_axisbelow(True)

    ax10.spines["top"].set_visible(False)
    ax10.spines["right"].set_visible(False)

else:

    ax10.text(
        0.5, 0.5,
        "Agency data unavailable",
        ha="center",
        va="center"
    )


# ==========================================
# DISPLAY DASHBOARD
# ==========================================

st.pyplot(
    fig,
    use_container_width=True
)


# ==========================================
# DOWNLOAD DASHBOARD
# ==========================================

buffer = io.BytesIO()

fig.savefig(
    buffer,
    format="png",
    dpi=300,
    bbox_inches="tight",
    facecolor=BG_COLOR
)

st.download_button(
    label="📥 Download Dashboard as PNG",
    data=buffer.getvalue(),
    file_name="urban_pulse_part2.png",
    mime="image/png"
)

plt.close(fig)

st.success(
    "Urban Pulse Part 2 Dashboard Generated Successfully!"
)
