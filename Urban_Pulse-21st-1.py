import datetime
import json
import folium
from folium.plugins import FastMarkerCluster, HeatMap
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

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
    .main { background-color: #f4f6f9; }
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
# 2. MYSQL DATA LOADING & PREPROCESSING
# ------------------------------------------------------------------------------
@st.cache_data(ttl=600)
def load_data_from_mysql(table_name: str = "nyc311_dt_13") -> pd.DataFrame:
  db_url = "mysql+pymysql://root:@localhost:3306/nyc311_db"
  conn = st.connection("mysql", type="sql", url=db_url)
  df = conn.query(f"SELECT * FROM {table_name};", ttl=600)

  # Parse timestamps safely
  if "created_dt" in df.columns and df["created_dt"].notna().any():
    df["created_dt"] = pd.to_datetime(df["created_dt"], errors="coerce")
  else:
    df["created_dt"] = pd.to_datetime(
        df["created_date"], format="%d-%m-%Y %H:%M", errors="coerce"
    )

  if "closed_dt" in df.columns and df["closed_dt"].notna().any():
    df["closed_dt"] = pd.to_datetime(df["closed_dt"], errors="coerce")
  else:
    df["closed_dt"] = pd.to_datetime(
        df["closed_date"], format="%d-%m-%Y %H:%M", errors="coerce"
    )

  # Compute or coerce resolution_time_hours
  if (
      "resolution_time_hours" not in df.columns
      or df["resolution_time_hours"].isna().all()
  ):
    df["resolution_time_hours"] = (
        df["closed_dt"] - df["created_dt"]
    ).dt.total_seconds() / 3600.0
  else:
    df["resolution_time_hours"] = pd.to_numeric(
        df["resolution_time_hours"], errors="coerce"
    )

  # Temporal features
  df["day_of_week"] = df["created_dt"].dt.day_name()
  df["hour_of_day"] = df["created_dt"].dt.hour

  # Clean categoricals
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

  # Standardized boolean closed flag
  df["is_closed"] = df["status"].str.lower().isin(["closed", "resolved"])

  return df


try:
  df = load_data_from_mysql("nyc311_dt_13")
except Exception as e:
  st.error(
      f"Failed to connect to MySQL (`nyc311_db.nyc311_dt_13`). Ensure MySQL is running.\n\nError: {e}"
  )
  st.stop()


# ------------------------------------------------------------------------------
# 3. SIDEBAR FILTERS
# ------------------------------------------------------------------------------
st.sidebar.title("🏙️ URBAN PULSE Filters")
st.sidebar.caption("Connected to MySQL: `nyc311_db.nyc311_dt_13`")

if st.sidebar.button("🔄 Refresh MySQL Data"):
  st.cache_data.clear()
  st.rerun()

df["created_dt"] = pd.to_datetime(df["created_dt"], errors="coerce")
valid_dates = df["created_dt"].dropna()

if not valid_dates.empty:
  min_date = valid_dates.min().date()
  max_date = valid_dates.max().date()
else:
  min_date = datetime.date.today()
  max_date = datetime.date.today()

date_range = st.sidebar.date_input(
    "Created Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

borough_options = sorted(df["borough"].unique().tolist())
selected_boroughs = st.sidebar.multiselect(
    "Borough", options=borough_options, default=borough_options
)

agency_options = df["agency"].value_counts().index.tolist()
selected_agencies = st.sidebar.multiselect(
    "Agency", options=agency_options, default=agency_options
)

category_options = df["complaint_type"].value_counts().index.tolist()
selected_categories = st.sidebar.multiselect(
    "Complaint Category (Empty = All)",
    options=category_options,
    default=[],
)

# Apply filters
filtered_df = df.copy()

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
  start_dt = pd.to_datetime(date_range[0])
  end_dt = pd.to_datetime(date_range[1]) + pd.Timedelta(days=1)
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

st.sidebar.divider()
st.sidebar.download_button(
    label="⬇️ Export Filtered Slice (CSV)",
    data=filtered_df.to_csv(index=False).encode("utf-8"),
    file_name="urban_pulse_filtered.csv",
    mime="text/csv",
)


# ------------------------------------------------------------------------------
# 4. HEADER & EXECUTIVE KPIs
# ------------------------------------------------------------------------------
st.title("URBAN PULSE — Citizen Complaint Intelligence & Resolution Analytics")
st.markdown(
    "Live operational monitoring from MySQL (`nyc311_dt_13`) of **NYC 311 service demand**, **closure performance**, and **SLA resolution tails**."
)

if filtered_df.empty:
  st.warning(
      "No records match the current filter selection. Adjust your sidebar filters."
  )
  st.stop()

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

kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)

with kpi1:
  st.metric(
      "Total Requests",
      f"{total_requests:,}",
      "100% Distinct IDs",
      delta_color="off",
  )
with kpi2:
  st.metric(
      "Recorded Closure",
      f"{recorded_closure_pct:.1f}%",
      f"{int(filtered_df['is_closed'].sum()):,} Closed Rows",
      delta_color="normal",
  )
with kpi3:
  st.metric(
      "Open Requests",
      f"{open_requests:,}",
      f"{100 - recorded_closure_pct:.1f}% Unclosed",
      delta_color="inverse",
  )
with kpi4:
  st.metric(
      "Median Resolution",
      f"{median_resolution:.2f} hrs",
      f"N = {len(valid_res_durations):,} Valid",
      delta_color="off",
  )
with kpi5:
  st.metric(
      "Over 72 Hours",
      f"{over_72_pct:.1f}%",
      f"{over_72_count:,} Exceeded SLA",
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
        filtered_df["complaint_type"].value_counts().head(10).reset_index()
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
    st.plotly_chart(fig_cats, width="stretch")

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
    st.plotly_chart(fig_ag, width="stretch")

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
            "#e7298a",
        ],
        text_auto=",",
    )
    fig_b.update_layout(
        showlegend=False, height=360, margin=dict(l=10, r=20, t=45, b=20)
    )
    st.plotly_chart(fig_b, width="stretch")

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
    st.plotly_chart(fig_st, width="stretch")

  day_order = [
      "Monday",
      "Tuesday",
      "Wednesday",
      "Thursday",
      "Friday",
      "Saturday",
      "Sunday",
  ]
  heat_df = (
      filtered_df.dropna(subset=["day_of_week", "hour_of_day"])
      .groupby(["day_of_week", "hour_of_day"])["unique_key"]
      .count()
      .unstack(fill_value=0)
      .reindex(day_order)
  )
  if not heat_df.empty:
    fig_heat = px.imshow(
        heat_df,
        labels=dict(
            x="Hour of Day (0–23)", y="Day of Week", color="Request Count"
        ),
        color_continuous_scale="Blues",
        title="Temporal Demand Heatmap: Weekday vs. Hour of Day",
        aspect="auto",
    )
    fig_heat.update_layout(height=340, margin=dict(l=10, r=20, t=45, b=20))
    st.plotly_chart(fig_heat, width="stretch")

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
    s4.error(f"**Skewness Coefficient:** {skew_val:+.2f}")

    log_scale = st.checkbox(
        "Use Log-10 Scale on Histogram Y-Axis", value=False
    )

    c_res1, c_res2 = st.columns(2)
    with c_res1:
      fig_hist = px.histogram(
          valid_res_durations,
          nbins=60,
          log_y=log_scale,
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
      st.plotly_chart(fig_hist, width="stretch")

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
      st.plotly_chart(fig_box, width="stretch")
  else:
    st.info("No valid closed resolution durations available for current filter.")

# === TAB 3: GEOSPATIAL & BOTTLENECK MATRIX ===
with tab3:
  c_geo, c_quad = st.columns(2)

  with c_geo:
    st.subheader("Geographic Complaint Concentration (Google Maps)")

    geo_valid = filtered_df[
        filtered_df["latitude"].between(40.45, 40.95)
        & filtered_df["longitude"].between(-74.30, -73.65)
    ]

    if not geo_valid.empty:
      map_mode = st.radio(
          "Google Map Layer",
          options=["Density Heatmap", "Clustered Pins"],
          horizontal=True,
      )

      geo_sample = geo_valid.sample(min(len(geo_valid), 5000), random_state=42)
      center_lat = geo_sample["latitude"].mean()
      center_lon = geo_sample["longitude"].mean()

      m = folium.Map(
          location=[center_lat, center_lon],
          zoom_start=10,
          tiles="https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}",
          attr="Google Maps",
      )

      folium.TileLayer(
          tiles="https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}",
          attr="Google Satellite Hybrid",
          name="Google Satellite",
          overlay=False,
          control=True,
      ).add_to(m)

      if map_mode == "Density Heatmap":
        heat_data = geo_sample[["latitude", "longitude"]].values.tolist()
        HeatMap(heat_data, radius=12, blur=15, max_zoom=13).add_to(m)
      else:
        marker_cluster = FastMarkerCluster(
            data=list(
                zip(
                    geo_sample["latitude"],
                    geo_sample["longitude"],
                    geo_sample["complaint_type"],
                )
            ),
            callback="""
                    function (row) {
                        var marker = L.marker(new L.LatLng(row[0], row[1]));
                        marker.bindPopup("<b>" + row[2] + "</b><br>Lat: " + row[0] + "<br>Lon: " + row[1]);
                        return marker;
                    };
                    """,
        )
        marker_cluster.add_to(m)

      folium.LayerControl().add_to(m)
      st_folium(m, use_container_width=True, height=440, returned_objects=[])
    else:
      st.info("No valid NYC coordinates available for current filters.")

  with c_quad:
    st.subheader("Operational Bottleneck Matrix")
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
      cat_matrix = (
          cat_matrix[cat_matrix["volume"] >= 20]
          .sort_values("volume", ascending=False)
          .head(25)
      )

      if not cat_matrix.empty:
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
            title="Top 25 Categories: Volume vs. Median SLA",
            labels={
                "volume": "Complaint Volume",
                "median_hrs": "Median Resolution (Hours)",
                "over_72_share": "% > 72h",
            },
        )
        fig_quad.add_vline(x=vol_med, line_dash="dash", line_color="#94a3b8")
        fig_quad.add_hline(y=dur_med, line_dash="dash", line_color="#94a3b8")
        fig_quad.add_annotation(
            x=cat_matrix["volume"].max() * 0.85,
            y=cat_matrix["median_hrs"].max() * 0.95,
            text="⚠️ HIGH VOLUME / SLOW SLA",
            showarrow=False,
            font=dict(color="#b91c1c", size=11),
        )
        fig_quad.update_layout(height=460, margin=dict(l=10, r=20, t=45, b=20))
        st.plotly_chart(fig_quad, width="stretch")
      else:
        st.info(
            "Not enough records per category (minimum 20) to display the bottleneck matrix."
        )
    else:
      st.info(
          "No valid closed resolution durations available for current filter."
      )