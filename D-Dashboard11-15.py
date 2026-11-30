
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
    page_title="Urban Pulse - Part 3",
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


if df.empty:
    st.warning("No records available in MySQL database.")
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


# Calculate resolution duration if unavailable

if "resolution_time_hours" not in df.columns:

    if "created_date" in df.columns and "closed_date" in df.columns:

        df["resolution_time_hours"] = (
            df["closed_date"] - df["created_date"]
        ).dt.total_seconds() / 3600

if "resolution_time_hours" in df.columns:

    df["resolution_time_hours"] = pd.to_numeric(
        df["resolution_time_hours"],
        errors="coerce"
    )


# ==========================================
# SIDEBAR FILTERS
# ==========================================

st.sidebar.header("Dashboard Filters")

def get_options(column):

    if column in df.columns:

        return ["All"] + sorted(
            df[column].dropna().astype(str).unique().tolist()
        )

    return ["All"]


borough_options = get_options("borough")
agency_options = get_options("agency")
status_options = get_options("status")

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


# ==========================================
# APPLY FILTERS
# ==========================================

filtered_df = df.copy()

if sel_borough != "All" and "borough" in df.columns:

    filtered_df = filtered_df[
        filtered_df["borough"].astype(str) == sel_borough
    ]

if sel_agency != "All" and "agency" in df.columns:

    filtered_df = filtered_df[
        filtered_df["agency"].astype(str) == sel_agency
    ]

if sel_status != "All" and "status" in df.columns:

    filtered_df = filtered_df[
        filtered_df["status"].astype(str) == sel_status
    ]


st.sidebar.metric(
    "Filtered Records",
    f"{len(filtered_df):,}"
)


if filtered_df.empty:

    st.warning("No records match the selected filters.")
    st.stop()


# ==========================================
# VALID RESOLUTION DATA
# ==========================================

if "resolution_time_hours" in filtered_df.columns:

    valid_df = filtered_df[
        filtered_df["resolution_time_hours"].notna() &
        (filtered_df["resolution_time_hours"] >= 0) &
        np.isfinite(filtered_df["resolution_time_hours"])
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
        Portfolio Visual Suite (Part 3 of 3):
        Outliers, Skewness, Geospatial Hotspots,
        Closure Rates & Priority Quadrant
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

    st.metric(
        "Total Records",
        f"{len(df):,}"
    )

with col2:

    st.metric(
        "Filtered Records",
        f"{len(filtered_df):,}"
    )

with col3:

    st.metric(
        "Valid Resolution Records",
        f"{len(valid_df):,}"
    )


# ==========================================
# DASHBOARD FIGURE
# ==========================================

fig = plt.figure(
    figsize=(16, 15.5),
    dpi=150
)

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
    "Portfolio Visual Suite (Part 3 of 3): Outliers, Skewness, Geospatial Hotspots, Closure Rates & Priority Quadrant",
    fontsize=10,
    color=MUTED_TEXT
)

gs3 = fig.add_gridspec(
    3, 2,
    height_ratios=[1.0, 1.15, 1.25],
    hspace=0.42,
    wspace=0.28,
    left=0.04,
    right=0.96,
    top=0.91,
    bottom=0.05
)


# ==========================================
# POINT 11: IQR OUTLIER INVESTIGATION
# ==========================================

ax11 = fig.add_subplot(gs3[0, 0])
ax11.set_facecolor(CARD_BG)

if not valid_df.empty:

    res_sample = valid_df[
        "resolution_time_hours"
    ].dropna()

    q1 = res_sample.quantile(0.25)
    q3 = res_sample.quantile(0.75)

    iqr = q3 - q1

    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr

    outliers = res_sample[
        (res_sample < lower_fence) |
        (res_sample > upper_fence)
    ]

    outlier_pct = (
        len(outliers) / len(res_sample) * 100
    )

    bp = ax11.boxplot(
        res_sample,
        orientation='horizontal',
        patch_artist=True,
        widths=0.45,
        showfliers=True,
        flierprops=dict(
            marker='o',
            markerfacecolor=AMBER_ORANGE,
            markeredgecolor='none',
            markersize=2.5,
            alpha=0.45
        ),
        boxprops=dict(
            facecolor=PRIMARY_BLUE,
            color=DARK_TEXT,
            alpha=0.85
        ),
        medianprops=dict(
            color='white',
            linewidth=2.2
        ),
        whiskerprops=dict(
            color=DARK_TEXT
        ),
        capprops=dict(
            color=DARK_TEXT
        )
    )

    ax11.axvline(
        upper_fence,
        color=AMBER_ORANGE,
        linestyle='--',
        linewidth=1.8,
        label=f'Upper Fence: {upper_fence:.2f} hrs'
    )

    ax11.text(
        0.98, 0.85,
        f"Outliers: {len(outliers):,}\n"
        f"Percentage: {outlier_pct:.2f}%\n"
        f"Q1: {q1:.2f} | Q3: {q3:.2f}",
        transform=ax11.transAxes,
        ha='right',
        va='top',
        fontsize=8.5,
        fontweight='bold',
        color=AMBER_ORANGE,
        bbox=dict(
            boxstyle='round,pad=0.35',
            facecolor='#fff7ed',
            edgecolor=AMBER_ORANGE
        )
    )

    ax11.set_title(
        "11. IQR-Based Outlier Investigation",
        fontsize=11.5,
        fontweight='bold',
        color=DARK_TEXT,
        loc='left',
        pad=10
    )

    ax11.set_xlabel(
        "Resolution Duration (Hours)",
        fontsize=9,
        color=MUTED_TEXT
    )

    ax11.set_yticks([])

    ax11.grid(
        True,
        axis='x',
        linestyle='--',
        alpha=0.5
    )

    ax11.spines['top'].set_visible(False)
    ax11.spines['right'].set_visible(False)
    ax11.spines['left'].set_visible(False)

    ax11.legend(
        loc='lower right',
        fontsize=7.5
    )

else:

    ax11.text(
        0.5, 0.5,
        "Resolution data unavailable",
        ha='center',
        va='center'
    )


# ==========================================
# POINT 12: SKEWNESS AND DISTRIBUTION
# ==========================================

ax12 = fig.add_subplot(gs3[0, 1])
ax12.set_facecolor(CARD_BG)

if not valid_df.empty:

    res_sample = valid_df[
        "resolution_time_hours"
    ].dropna()

    mean_value = res_sample.mean()
    median_value = res_sample.median()
    skew_value = res_sample.skew()

    sns.histplot(
        res_sample,
        bins=55,
        kde=True,
        ax=ax12,
        color=PRIMARY_BLUE,
        alpha=0.45,
        edgecolor='white'
    )

    ax12.axvline(
        median_value,
        color=TEAL_GREEN,
        linestyle='-',
        linewidth=2.2,
        label=f'Median: {median_value:.2f} hrs'
    )

    ax12.axvline(
        mean_value,
        color=AMBER_ORANGE,
        linestyle='--',
        linewidth=2.2,
        label=f'Mean: {mean_value:.2f} hrs'
    )

    skew_description = (
        "Right-Skewed" if skew_value > 0.5
        else "Left-Skewed" if skew_value < -0.5
        else "Approximately Symmetric"
    )

    ax12.text(
        0.97, 0.95,
        f"Skewness: {skew_value:.2f}\n"
        f"{skew_description}\n"
        f"Mean: {mean_value:.2f} hrs\n"
        f"Median: {median_value:.2f} hrs",
        transform=ax12.transAxes,
        ha='right',
        va='top',
        fontsize=8.5,
        fontweight='bold',
        color=DARK_TEXT,
        bbox=dict(
            boxstyle='round,pad=0.4',
            facecolor='#f8fafc',
            edgecolor='#cbd5e1'
        )
    )

    ax12.set_title(
        "12. Resolution-Time Skewness & Long-Tail Distribution",
        fontsize=11.5,
        fontweight='bold',
        color=DARK_TEXT,
        loc='left',
        pad=10
    )

    ax12.set_xlabel(
        "Resolution Duration (Hours)",
        fontsize=9,
        color=MUTED_TEXT
    )

    ax12.set_ylabel(
        "Ticket Frequency",
        fontsize=9,
        color=MUTED_TEXT
    )

    ax12.set_xlim(
        left=0,
        right=max(
            res_sample.quantile(0.99) * 1.2,
            1
        )
    )

    ax12.legend(
        loc='upper left',
        fontsize=8
    )

    ax12.spines['top'].set_visible(False)
    ax12.spines['right'].set_visible(False)

else:

    ax12.text(
        0.5, 0.5,
        "Resolution data unavailable",
        ha='center',
        va='center'
    )


# ==========================================
# POINT 13: GEOGRAPHIC COMPLAINT CONCENTRATION
# ==========================================

ax13 = fig.add_subplot(gs3[1, 0])
ax13.set_facecolor('#eef2f6')

geo_cols = [
    "latitude",
    "longitude"
]

if (
    all(col in filtered_df.columns for col in geo_cols)
):

    geo_df = filtered_df.copy()

    geo_df["latitude"] = pd.to_numeric(
        geo_df["latitude"],
        errors="coerce"
    )

    geo_df["longitude"] = pd.to_numeric(
        geo_df["longitude"],
        errors="coerce"
    )

    geo_df = geo_df.dropna(
        subset=geo_cols
    )

    # Remove invalid geographical coordinates

    geo_df = geo_df[
        geo_df["latitude"].between(-90, 90) &
        geo_df["longitude"].between(-180, 180)
    ]

    # NYC geographical boundary check

    geo_df = geo_df[
        geo_df["latitude"].between(40.49, 40.92) &
        geo_df["longitude"].between(-74.26, -73.68)
    ]

    if not geo_df.empty:

        # Sample large datasets for faster plotting

        plot_geo = geo_df.sample(
            n=min(len(geo_df), 20000),
            random_state=101
        )

        if "borough" in plot_geo.columns:

            sns.scatterplot(
                data=plot_geo,
                x="longitude",
                y="latitude",
                hue="borough",
                palette="Set2",
                s=9,
                alpha=0.45,
                linewidth=0,
                ax=ax13
            )

        else:

            ax13.scatter(
                plot_geo["longitude"],
                plot_geo["latitude"],
                s=5,
                alpha=0.4,
                color=PRIMARY_BLUE
            )

        ax13.set_xlim(-74.26, -73.68)
        ax13.set_ylim(40.49, 40.92)

        ax13.set_xlabel(
            "Longitude (°W)",
            fontsize=9,
            color=MUTED_TEXT
        )

        ax13.set_ylabel(
            "Latitude (°N)",
            fontsize=9,
            color=MUTED_TEXT
        )

        ax13.grid(
            True,
            linestyle=':',
            alpha=0.6
        )

        ax13.legend(
            loc='upper left',
            fontsize=7,
            title="Borough",
            title_fontsize=8
        )

    else:

        ax13.text(
            0.5, 0.5,
            "No valid NYC coordinates available",
            ha='center',
            va='center',
            transform=ax13.transAxes
        )

else:

    ax13.text(
        0.5, 0.5,
        "Latitude / Longitude columns unavailable",
        ha='center',
        va='center',
        transform=ax13.transAxes
    )

ax13.set_title(
    "13. Geographic Complaint Concentration (NYC)",
    fontsize=11.5,
    fontweight='bold',
    color=DARK_TEXT,
    loc='left',
    pad=10
)

ax13.spines['top'].set_visible(False)
ax13.spines['right'].set_visible(False)


# ==========================================
# POINT 14: CLOSURE RATE BY AGENCY
# ==========================================

ax14 = fig.add_subplot(gs3[1, 1])
ax14.set_facecolor(CARD_BG)

if "agency" in filtered_df.columns:

    closure_df = filtered_df.copy()

    # Use closed_date as the primary closure indicator

    if "closed_date" in closure_df.columns:

        closure_df["is_closed"] = (
            closure_df["closed_date"].notna()
        )

    elif "status" in closure_df.columns:

        closure_df["is_closed"] = (
            closure_df["status"]
            .astype(str)
            .str.strip()
            .str.lower()
            .isin([
                "closed",
                "resolved"
            ])
        )

    else:

        closure_df["is_closed"] = np.nan

    if closure_df["is_closed"].notna().any():

        closure_stats = (
            closure_df.groupby("agency")
            .agg(
                total_tickets=("is_closed", "count"),
                closed_tickets=("is_closed", "sum")
            )
        )

        closure_stats["closed_rate"] = (
            closure_stats["closed_tickets"] /
            closure_stats["total_tickets"] * 100
        )

        closure_stats["open_rate"] = (
            100 - closure_stats["closed_rate"]
        )

        closure_stats = (
            closure_stats
            .sort_values(
                "closed_rate",
                ascending=True
            )
            .tail(10)
        )

        if not closure_stats.empty:

            y_pos = np.arange(
                len(closure_stats)
            )

            ax14.barh(
                y_pos,
                closure_stats["closed_rate"],
                color=TEAL_GREEN,
                height=0.58,
                label='Closed / Resolved (%)'
            )

            ax14.barh(
                y_pos,
                closure_stats["open_rate"],
                left=closure_stats["closed_rate"],
                color='#e2e8f0',
                height=0.58,
                label='Open / Unclosed (%)'
            )

            ax14.set_yticks(y_pos)

            ax14.set_yticklabels(
                closure_stats.index.astype(str),
                fontsize=8.5,
                fontweight='bold',
                color=DARK_TEXT
            )

            ax14.set_xlim(0, 100)

            ax14.set_xlabel(
                "Percentage of Agency Tickets (%)",
                fontsize=9,
                color=MUTED_TEXT
            )

            for idx, rate in enumerate(
                closure_stats["closed_rate"]
            ):

                ax14.text(
                    rate / 2,
                    idx,
                    f"{rate:.1f}%",
                    va='center',
                    ha='center',
                    fontsize=8,
                    fontweight='bold',
                    color='white'
                )

            ax14.legend(
                loc='lower right',
                fontsize=7
            )

            ax14.spines['top'].set_visible(False)
            ax14.spines['right'].set_visible(False)

        else:

            ax14.text(
                0.5, 0.5,
                "Agency closure data unavailable",
                ha='center',
                va='center'
            )

    else:

        ax14.text(
            0.5, 0.5,
            "Closure indicator unavailable",
            ha='center',
            va='center'
        )

else:

    ax14.text(
        0.5, 0.5,
        "Agency column unavailable",
        ha='center',
        va='center'
    )

ax14.set_title(
    "14. Recorded Closure-Rate Comparison by Agency",
    fontsize=11.5,
    fontweight='bold',
    color=DARK_TEXT,
    loc='left',
    pad=10
)


# ==========================================
# POINT 15: PRIORITY BOTTLENECK QUADRANT
# ==========================================

ax15 = fig.add_subplot(gs3[2, :])
ax15.set_facecolor(CARD_BG)

if (
    not valid_df.empty
    and "complaint_type" in valid_df.columns
):

    # Count distinct complaint tickets when possible

    if "unique_key" in valid_df.columns:

        volume_stats = (
            valid_df.groupby("complaint_type")
            .agg(
                volume=("unique_key", "nunique"),
                median_duration=(
                    "resolution_time_hours",
                    "median"
                )
            )
        )

    else:

        volume_stats = (
            valid_df.groupby("complaint_type")
            .agg(
                volume=("resolution_time_hours", "count"),
                median_duration=(
                    "resolution_time_hours",
                    "median"
                )
            )
        )

    volume_stats = (
        volume_stats
        .sort_values("volume", ascending=False)
        .head(15)
    )

    if not volume_stats.empty:

        # Benchmarks

        vol_bench = 6000
        dur_bench = 12.0

        max_volume = max(
            volume_stats["volume"].max() * 1.12,
            vol_bench * 1.2
        )

        max_duration = max(
            volume_stats["median_duration"].max() * 1.15,
            dur_bench * 1.5
        )

        ax15.axvline(
            vol_bench,
            color='#94a3b8',
            linestyle='--',
            linewidth=1.2
        )

        ax15.axhline(
            dur_bench,
            color='#94a3b8',
            linestyle='--',
            linewidth=1.2
        )

        ax15.axvspan(
            vol_bench,
            max_volume,
            ymin=min(dur_bench / max_duration, 1),
            ymax=1.0,
            color=AMBER_ORANGE,
            alpha=0.09
        )

        ax15.text(
            max_volume * 0.98,
            max_duration * 0.96,
            "CRITICAL PRIORITY QUADRANT\n"
            "(High Volume + Long Resolution)",
            ha='right',
            va='top',
            fontsize=9,
            fontweight='bold',
            color=AMBER_ORANGE,
            bbox=dict(
                boxstyle='round,pad=0.35',
                facecolor='#fff7ed',
                edgecolor=AMBER_ORANGE
            )
        )

        for name, row in volume_stats.iterrows():

            vol = row["volume"]
            dur = row["median_duration"]

            is_critical = (
                vol >= vol_bench and
                dur >= dur_bench
            )

            if is_critical:

                color = AMBER_ORANGE

            elif vol >= vol_bench:

                color = PRIMARY_BLUE

            else:

                color = TEAL_GREEN

            size = (vol / max_volume) * 700 + 80

            ax15.scatter(
                vol,
                dur,
                s=size,
                color=color,
                alpha=0.85,
                edgecolors=DARK_TEXT,
                linewidth=1,
                zorder=4
            )

            # Label positioning

            offset_x = max_volume * 0.015
            offset_y = max_duration * 0.025

            ha_align = 'left'

            if vol > max_volume * 0.80:

                offset_x = -max_volume * 0.015
                ha_align = 'right'

            ax15.annotate(
                f"{str(name)[:28]}\n"
                f"({vol:,} | {dur:.1f}h)",
                (vol, dur),
                xytext=(offset_x, offset_y),
                textcoords="offset points",
                fontsize=7.5,
                fontweight='bold' if is_critical else 'normal',
                color=DARK_TEXT,
                ha=ha_align
            )

        ax15.set_xlim(0, max_volume)
        ax15.set_ylim(0, max_duration)

        ax15.set_xlabel(
            "Complaint Volume (Benchmark = 6,000 tickets)",
            fontsize=9.5,
            fontweight='bold',
            color=MUTED_TEXT
        )

        ax15.set_ylabel(
            "Median Resolution Duration (Benchmark = 12 Hours)",
            fontsize=9.5,
            fontweight='bold',
            color=MUTED_TEXT
        )

        ax15.grid(
            True,
            linestyle=':',
            alpha=0.5
        )

    else:

        ax15.text(
            0.5, 0.5,
            "Complaint category data unavailable",
            ha='center',
            va='center'
        )

else:

    ax15.text(
        0.5, 0.5,
        "Valid resolution or complaint category data unavailable",
        ha='center',
        va='center'
    )

ax15.set_title(
    "15. Operational Bottleneck Matrix: Complaint Volume vs. Median Resolution Duration",
    fontsize=11.5,
    fontweight='bold',
    color=DARK_TEXT,
    loc='left',
    pad=10
)

ax15.spines['top'].set_visible(False)
ax15.spines['right'].set_visible(False)


# ==========================================
# DISPLAY DASHBOARD
# ==========================================

plt.tight_layout(rect=[0, 0, 1, 0.93])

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
    format='png',
    dpi=300,
    bbox_inches='tight',
    facecolor=BG_COLOR
)

st.download_button(
    label="📥 Download Dashboard as PNG",
    data=buffer.getvalue(),
    file_name="urban_pulse_part3_points_11_to_15.png",
    mime="image/png"
)

plt.close(fig)


# ==========================================
# ADDITIONAL DATA SUMMARY
# ==========================================

st.subheader("Part 3 – Analytical Summary")

if not valid_df.empty:

    c1, c2, c3, c4 = st.columns(4)

    resolution = valid_df["resolution_time_hours"]

    with c1:
        st.metric(
            "Mean Resolution",
            f"{resolution.mean():.2f} hrs"
        )

    with c2:
        st.metric(
            "Median Resolution",
            f"{resolution.median():.2f} hrs"
        )

    with c3:
        st.metric(
            "Resolution Skewness",
            f"{resolution.skew():.2f}"
        )

    with c4:
        st.metric(
            "IQR",
            f"{resolution.quantile(0.75) - resolution.quantile(0.25):.2f} hrs"
        )

st.success(
    "Urban Pulse Part 3 Dashboard Generated Successfully!"
)
