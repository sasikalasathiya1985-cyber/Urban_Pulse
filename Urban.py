import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ------------------------------------------------------------------------------
# 1. PAGE CONFIGURATION & CUSTOM STYLING
# ------------------------------------------------------------------------------
st.set_page_config(
    page_title="URBAN PULSE | NYC 311 Intelligence",
    page_icon="🏙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main {
        background-color: #f4f6f9;
    }
    div[data-testid="stMetric"] {
        background-color: #ffffff;
        border: 1px solid #dce1e8;
        border-top: 4px solid #2b5c8f;
        padding: 16px 20px;
        border-radius: 10px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
    }
    div[data-testid="stMetric"] label {
        font-weight: 700;
        color: #5a677d;
        text-transform: uppercase;
        font-size: 0.78rem;
    }
    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
        font-size: 1.85rem;
        font-weight: 800;
        color: #1a202c;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------------------
# 2. DATA LOADING & PREPROCESSING (CACHED)
# ------------------------------------------------------------------------------
@st.cache_data
def load_data(filepath: str = "geo_nyc311_151.csv") -> pd.DataFrame:
  df = pd.read_csv(filepath)

  # Parse timestamps and compute resolution duration in hours
  df["created_dt"] = pd.to_datetime(
      df["created_date"], format="%d-%m-%Y %H:%M", errors="coerce"
  )
  df["closed_dt"] = pd.to_datetime(
      df["closed_date"], format="%d-%m-%Y %H:%M", errors="coerce"
  )
  df["resolution_time_hours"] = (
      df["closed_dt"] - df["created_dt"]
  ).dt.total_seconds() / 3600.0

  # Clean categorical fields
  df["borough"] = (
      df["borough"]
      .fillna("UNSPECIFIED")
      .astype(str)
      .str.strip()
      .str.upper()
  )
  df["agency"] = df["agency"].fillna("UNKNOWN").astype(str).str.strip()
  df["complaint_type"] = (
      df["complaint_type"].fillna("Other").astype(str).str.strip()
  )
  df["status"] = df["status"].fillna("Unknown").astype(str).str.strip()

  # Standardized closed flag
  df["is_closed"] = df["status"].str.lower().isin(["closed", "resolved"])

  return df


df = load_data()

# ------------------------------------------------------------------------------
# 3. SIDEBAR FILTERS
# ------------------------------------------------------------------------------
st.sidebar.title("🏙️ URBAN PULSE Filters")
st.sidebar.caption("Filter citizen service requests across NYC.")

# Date range filter
valid_dates = df["created_dt"].dropna()
min_date = valid_dates.min().date()
max_date = valid_dates.max().date()

date_range = st.sidebar.date_input(
    "Created Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

# Borough filter
borough_options = sorted(df["borough"].unique().tolist())
selected_boroughs = st.sidebar.multiselect(
    "Borough",
    options=borough_options,
    default=borough_options,
)

# Agency filter
agency_options = df["agency"].value_counts().index.tolist()
selected_agencies = st.sidebar.multiselect(
    "Agency",
    options=agency_options,
    default=agency_options,
)

# Complaint Category filter (Top 25 default or all)
category_options = df["complaint_type"].value_counts().index.tolist()
selected_categories = st.sidebar.multiselect(
    "Complaint Category (Leave empty for all)",
    options=category_options,
    default=[],
)

# Apply filters
filtered_df = df.copy()

if isinstance(date_range, tuple) and len(date_range) == 2:
  start_dt, end_dt = pd.to_datetime(date_range[0]), pd.to_datetime(
      date_range[1]
  ) + pd.Timedelta(days=1)
  filtered_df = filtered_df[
      (filtered_df["created_dt"] >= start_dt)
      & (filtered_df["created_dt"] < end_dt)
  ]

if selected_boroughs:
  filtered_df = filtered_df[filtered_df["borough"].isin(selected_boroughs)]

if selected_agencies:
  filtered_df = filtered_df[filtered_df["agency"].isin(selected_agencies)]

if selected_categories:
  filtered_df = filtered_df[
      filtered_df["complaint_type"].isin(selected_categories)
  ]

# ------------------------------------------------------------------------------
# 4. HEADER & FIVE EXECUTIVE DASHBOARD KPIs
# ------------------------------------------------------------------------------
st.title("URBAN PULSE — Citizen Complaint Intelligence & Resolution Analytics")
st.markdown(
    "Interactive operational monitoring of **NYC 311 service demand**, **closure performance**, and **SLA resolution tails**."
)

if filtered_df.empty:
  st.warning(
      "No records match the current filter selection. Adjust your sidebar filters."
  )
  st.stop()

# Compute the Five Dashboard KPIs
total_requests = filtered_df["unique_key"].nunique()
recorded_closure_pct = filtered_df["is_closed"].mean() * 100
open_requests = int((~filtered_df["is_closed"]).sum())

valid_res_durations = filtered_df.loc[
    filtered_df["resolution_time_hours"].notna()
    & (filtered_df["resolution_time_hours"] >= 0),
    "resolution_time_hours",
]

if len(valid_res_durations) > 0:
  median_resolution = valid_res_durations.median()
  over_72_pct = (valid_res_durations > 72.0).mean() * 100
  over_72_count = int((valid_res_durations > 72.0).sum())
else:
  median_resolution = 0.0
  over_72_pct = 0.0
  over_72_count = 0

# Render 5 KPI Columns
kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)

with kpi1:
  st.metric(
      label="Total Requests",
      value=f"{total_requests:,}",
      delta="100% Distinct IDs",
      delta_color="off",
  )

with kpi2:
  st.metric(
      label="Recorded Closure",
      value=f"{recorded_closure_pct:.1f}%",
      delta=f"{int(filtered_df['is_closed'].sum()):,} Closed Rows",
      delta_color="normal",
  )

with kpi3:
  st.metric(
      label="Open Requests",
      value=f"{open_requests:,}",
      delta=f"{100 - recorded_closure_pct:.1f}% Unclosed",
      delta_color="inverse",
  )

with kpi4:
  st.metric(
      label="Median Resolution",
      value=f"{median_resolution:.2f} hrs",
      delta=f"N = {len(valid_res_durations):,} Valid",
      delta_color="off",
  )

with kpi5:
  st.metric(
      label="Over 72 Hours",
      value=f"{over_72_pct:.1f}%",
      delta=f"{over_72_count:,} Exceeded SLA",
      delta_color="inverse",
  )

st.divider()

# ------------------------------------------------------------------------------
# 5. ANALYTICAL VISUALIZATIONS (TABS)
# ------------------------------------------------------------------------------
tab1, tab2, tab3 = st.tabs([
    "📊 Demand & Agency Workload",
    "⏱️ SLA, Outliers & Skewness",
    "🗺️ Geospatial & Bottleneck Matrix",
])

# === TAB 1: DEMAND & WORKLOAD ===
with tab1:
  col_left, col_right = st.columns(2)

  with col_left:
    top_cats = (
        filtered_df["complaint_type"]
        .value_counts()
        .head(10)
        .reset_index()
    )
    top_cats.columns = ["Complaint Category", "Requests"]
    fig_cats = px.bar(
        top_cats.iloc[::-1],
        x="Requests",
        y="Complaint Category",
        orientation="h",
        title="Top 10 Complaint Categories by Volume",
        text_auto=",",
        color_discrete_sequence=["#2b5c8f"],
    )
    fig_cats.update_layout(height=420, margin=dict(l=10, r=20, t=45, b=20))
    st.plotly_chart(fig_cats, use_container_width=True)

  with col_right:
    ag_load = (
        filtered_df.groupby("agency")
        .agg(
            total=("unique_key", "count"),
            closure_rate=("is_closed", lambda x: x.mean() * 100),
        )
        .sort_values("total", ascending=False)
        .head(10)
        .reset_index()
    )
    fig_ag = px.bar(
        ag_load,
        x="agency",
        y="total",
        color="closure_rate",
        color_continuous_scale="Tealgrn",
        title="Agency Workload Volume & Closure Rate (%)",
        labels={
            "agency": "Agency",
            "total": "Assigned Requests",
            "closure_rate": "Closure %",
        },
        text_auto=",",
    )
    fig_ag.update_layout(height=420, margin=dict(l=10, r=20, t=45, b=20))
    st.plotly_chart(fig_ag, use_container_width=True)

  # Borough & Status Breakdown
  c_b1, c_b2 = st.columns(2)
  with c_b1:
    b_vol = filtered_df["borough"].value_counts().reset_index()
    b_vol.columns = ["Borough", "Requests"]
    fig_b = px.bar(
        b_vol,
        x="Borough",
        y="Requests",
        title="Request Volume by Borough",
        color="Borough",
        color_discrete_sequence=[
            "#2b5c8f",
            "#1b9e77",
            "#7570b3",
            "#d95f02",
            "#64748b",
        ],
        text_auto=",",
    )
    fig_b.update_layout(
        showlegend=False, height=360, margin=dict(l=10, r=20, t=45, b=20)
    )
    st.plotly_chart(fig_b, use_container_width=True)

  with c_b2:
    st_vol = filtered_df["status"].value_counts().reset_index()
    st_vol.columns = ["Status", "Count"]
    fig_st = px.pie(
        st_vol,
        names="Status",
        values="Count",
        hole=0.45,
        title="Recorded Request Status Distribution",
        color_discrete_sequence=[
            "#1b9e77",
            "#2b5c8f",
            "#d95f02",
            "#7570b3",
            "#94a3b8",
        ],
    )
    fig_st.update_layout(height=360, margin=dict(l=10, r=20, t=45, b=20))
    st.plotly_chart(fig_st, use_container_width=True)

# === TAB 2: SLA, OUTLIERS & SKEWNESS ===
with tab2:
  if len(valid_res_durations) > 0:
    q1, med, q3 = valid_res_durations.quantile([0.25, 0.50, 0.75])
    iqr = q3 - q1
    upper_fence = q3 + 1.5 * iqr
    skew_val = valid_res_durations.skew()

    s1, s2, s3, s4 = st.columns(4)
    s1.info(f"**Mean Duration:** {valid_res_durations.mean():.2f} hrs")
    s2.success(f"**IQR (Q3 - Q1):** {iqr:.2f} hrs")
    s3.warning(f"**IQR Outlier Fence:** > {upper_fence:.2f} hrs")
    s4.error(f"**Skewness Coefficient:** +{skew_val:.2f}")

    c_res1, c_res2 = st.columns(2)
    with c_res1:
      fig_hist = px.histogram(
          valid_res_durations,
          nbins=60,
          title="Resolution Duration Distribution & 72-Hour SLA Threshold",
          labels={"value": "Resolution Time (Hours)"},
          color_discrete_sequence=["#2b5c8f"],
      )
      fig_hist.add_vline(
          x=med,
          line_dash="solid",
          line_color="#1b9e77",
          annotation_text=f"Median ({med:.1f}h)",
      )
      fig_hist.add_vline(
          x=72.0,
          line_dash="dash",
          line_color="#d95f02",
          annotation_text="72h Threshold",
      )
      fig_hist.update_layout(
          showlegend=False, height=400, margin=dict(l=10, r=20, t=45, b=20)
      )
      st.plotly_chart(fig_hist, use_container_width=True)

    with c_res2:
      fig_box = px.box(
          x=valid_res_durations,
          title="IQR Outlier Investigation (Horizontal Box Plot)",
          labels={"x": "Resolution Time (Hours)"},
          color_discrete_sequence=["#2b5c8f"],
      )
      fig_box.add_vline(
          x=upper_fence,
          line_dash="dash",
          line_color="#d95f02",
          annotation_text=f"Upper Fence ({upper_fence:.1f}h)",
      )
      fig_box.update_layout(height=400, margin=dict(l=10, r=20, t=45, b=20))
      st.plotly_chart(fig_box, use_container_width=True)
  else:
    st.info("No valid closed resolution durations available for current filter.")

# === TAB 3: GEOSPATIAL & BOTTLENECK MATRIX ===
with tab3:
  c_geo, c_quad = st.columns(2)

  with c_geo:
    geo_valid = filtered_df.dropna(subset=["latitude", "longitude"])
    geo_sample = geo_valid.sample(min(len(geo_valid), 8000), random_state=42)
    fig_map = px.scatter_mapbox(
        geo_sample,
        lat="latitude",
        lon="longitude",
        color="borough",
        hover_name="complaint_type",
        hover_data=["agency", "status"],
        zoom=9.5,
        mapbox_style="carto-positron",
        title="Geographic Complaint Concentration (Sampled up to 8,000 pts)",
        opacity=0.6,
    )
    fig_map.update_layout(height=460, margin=dict(l=0, r=0, t=45, b=0))
    st.plotly_chart(fig_map, use_container_width=True)

  with c_quad:
    valid_only = filtered_df[
        filtered_df["resolution_time_hours"].notna()
        & (filtered_df["resolution_time_hours"] >= 0)
    ]
    if not valid_only.empty:
      cat_matrix = (
          valid_only.groupby("complaint_type")
          .agg(
              volume=("unique_key", "count"),
              median_hrs=("resolution_time_hours", "median"),
              over_72_share=(
                  "resolution_time_hours",
                  lambda x: (x > 72).mean() * 100,
              ),
          )
          .reset_index()
      )
      cat_matrix = cat_matrix[cat_matrix["volume"] >= 20].head(25)

      vol_med = cat_matrix["volume"].median()
      dur_med = cat_matrix["median_hrs"].median()

      fig_quad = px.scatter(
          cat_matrix,
          x="volume",
          y="median_hrs",
          size="volume",
          color="over_72_share",
          color_continuous_scale="YlOrRd",
          hover_name="complaint_type",
          title="Operational Bottleneck Matrix (Volume vs. Median Duration)",
          labels={
              "volume": "Complaint Volume",
              "median_hrs": "Median Resolution (Hours)",
              "over_72_share": "% > 72h",
          },
      )
      fig_quad.add_vline(x=vol_med, line_dash="dash", line_color="#94a3b8")
      fig_quad.add_hline(y=dur_med, line_dash="dash", line_color="#94a3b8")
      fig_quad.update_layout(height=460, margin=dict(l=10, r=20, t=45, b=20))
      st.plotly_chart(fig_quad, use_container_width=True)