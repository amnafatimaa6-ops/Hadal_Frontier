from pathlib import Path
import io
import zipfile
import textwrap
import numpy as np
import pandas as pd
import requests
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from PIL import Image

# Optional raster support: the RA3 archive does not contain a bathymetry grid.
try:
    import rasterio
    from rasterio.io import MemoryFile
    RASTERIO_AVAILABLE = True
except Exception:
    RASTERIO_AVAILABLE = False

# ---------------------------------------------------------------------
# CONFIG + VISUAL IDENTITY
# ---------------------------------------------------------------------
st.set_page_config(
    page_title="THE HADAL FRONTIER | Research Explorer",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

def locate(filename):
    # Locate archived files in the bundled data/ folder or nested RA3 folders.
    candidates = [DATA / filename, ROOT / filename]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    for candidate in ROOT.rglob(filename):
        if candidate.is_file():
            return candidate
    return None

LEADERBOARD_PATH = locate("HADAL_AI_DISCOVERY_LEADERBOARD.csv")
RANKS_PATH = locate("SIMULATED_RANKINGS.csv")
WEIGHTS_PATH = locate("WEIGHT_SENSITIVITY_EXPERIMENTS.csv")
METHOD_PATH = locate("RESEARCH_METHODOLOGY.txt")
DASHBOARD_PATH = locate("HADAL_AI_RESEARCH_DASHBOARD.png")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
:root { --ink:#e8f2f5; --muted:#8ba7b5; --cyan:#58e1df; --blue:#247da0; }
html, body, [class*="css"] { font-family:'Manrope',sans-serif; }
.stApp {
  background:
    radial-gradient(ellipse at 15% 0%, rgba(20,104,131,.25), transparent 42%),
    radial-gradient(ellipse at 95% 15%, rgba(32,61,105,.24), transparent 35%),
    linear-gradient(160deg,#06131d 0%,#081d2a 48%,#06121b 100%);
  color:var(--ink);
}
.block-container { padding-top:1.6rem; padding-bottom:3rem; max-width:1500px; }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#071722,#0a2330); border-right:1px solid #1c4352; }
[data-testid="stMetric"] {
  background:linear-gradient(145deg,rgba(18,52,67,.78),rgba(9,29,42,.85));
  border:1px solid rgba(88,225,223,.18); padding:17px 18px; border-radius:13px;
}
[data-testid="stMetricLabel"] { color:#9ab8c5 !important; }
[data-testid="stMetricValue"] { color:#eafcff !important; font-family:'DM Mono',monospace; }
h1,h2,h3 { letter-spacing:-.035em; }
h1 { font-weight:800; }
.hero {
  padding:28px 30px; border-radius:18px; margin-bottom:20px;
  background:linear-gradient(110deg,rgba(12,49,65,.96),rgba(9,29,47,.86));
  border:1px solid rgba(88,225,223,.28);
  box-shadow:0 18px 55px rgba(0,0,0,.22);
}
.kicker { color:#64e6e1; font:500 11px 'DM Mono',monospace; letter-spacing:.22em; }
.hero-title { font-size:clamp(30px,4vw,54px); font-weight:800; line-height:1.03; margin:10px 0 12px; }
.hero-sub { color:#a8c4cf; font-size:15px; max-width:850px; line-height:1.7; }
.section-label { color:#62dcd9; font:500 11px 'DM Mono',monospace; letter-spacing:.17em; text-transform:uppercase; }
.panel {
  background:rgba(11,34,48,.72); border:1px solid rgba(113,177,194,.16);
  border-radius:15px; padding:18px 20px; margin:8px 0 16px;
}
.small-muted { color:#91aeba; font-size:13px; line-height:1.65; }
.tag {
  display:inline-block; border:1px solid rgba(88,225,223,.3); color:#80e9e4;
  border-radius:30px; padding:5px 10px; font:11px 'DM Mono',monospace;
  margin-right:6px; margin-bottom:5px;
}
div[data-testid="stDataFrame"] { border:1px solid #1d4656; border-radius:12px; }
.stTabs [data-baseweb="tab-list"] { gap:8px; }
.stTabs [data-baseweb="tab"] { background:#0d2634; border-radius:9px 9px 0 0; padding:10px 18px; }
.stTabs [aria-selected="true"] { color:#65e4df !important; }
hr { border-color:rgba(119,174,189,.18); }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------
# LOAD THE ACTUAL RA3 ARTIFACTS
# ---------------------------------------------------------------------
@st.cache_data
def load_csv(path_string):
    return pd.read_csv(path_string)

if LEADERBOARD_PATH is None:
    st.error("RA3 leaderboard missing. Re-extract the complete app bundle and keep its included data/ folder beside app.py.")
    st.stop()

leader = load_csv(str(LEADERBOARD_PATH))
required = {
    "Feature_ID", "Latitude", "Longitude", "Maximum_Depth_m",
    "Mean_Depth_m", "Area_km2", "Stable_Fraction_pct",
    "Discovery_Score_pct", "NOAA_GEBCO_MAE_m"
}
missing = required - set(leader.columns)
if missing:
    st.error(f"The leaderboard is missing required fields: {', '.join(sorted(missing))}")
    st.stop()

leader = leader.sort_values("Research_Priority" if "Research_Priority" in leader else "Discovery_Score_pct",
                            ascending=True if "Research_Priority" in leader else False).reset_index(drop=True)

ranks = load_csv(str(RANKS_PATH)) if RANKS_PATH else None
weights = load_csv(str(WEIGHTS_PATH)) if WEIGHTS_PATH else None

methodology = ""
if METHOD_PATH:
    methodology = METHOD_PATH.read_text(encoding="utf-8", errors="replace")

# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------
def fmt(value, digits=2, suffix=""):
    try:
        if pd.isna(value):
            return "—"
        return f"{float(value):,.{digits}f}{suffix}"
    except Exception:
        return "—"

def feature_label(row):
    return f"Feature {int(row['Feature_ID'])}"

def interpretation(row):
    bits = []
    depth = row.get("Maximum_Depth_m", np.nan)
    stable = row.get("Stable_Fraction_pct", np.nan)
    score = row.get("Discovery_Score_pct", np.nan)
    mae = row.get("NOAA_GEBCO_MAE_m", np.nan)
    area = row.get("Area_km2", np.nan)

    if pd.notna(depth):
        bits.append(f"Maximum mapped depth is {depth:,.1f} m.")
    if pd.notna(stable):
        if stable >= 70:
            bits.append(f"Persistence is comparatively high ({stable:.1f}% stable area), supporting spatial repeatability within the tested workflow.")
        elif stable >= 30:
            bits.append(f"Stable area is intermediate ({stable:.1f}%); the candidate is more sensitive to the persistence criterion.")
        else:
            bits.append(f"Stable area is limited ({stable:.1f}%), so its mapped footprint is less persistent.")
    if pd.notna(area):
        bits.append(f"Mapped area is {area:,.2f} km².")
    if pd.notna(mae):
        bits.append(f"Reported NOAA–GEBCO MAE is {mae:.1f} m; this is a cross-product difference metric, not independent ground truth.")
    if pd.notna(score):
        bits.append(f"The supplied composite discovery-priority score is {score:.2f}%.")
    bits.append("This is a prioritisation result, not confirmation of a new geological feature.")
    return " ".join(bits)

def plotly_theme(fig, height=560):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Manrope, sans-serif", color="#d9edf2"),
        margin=dict(l=10, r=10, t=48, b=10),
        legend=dict(bgcolor="rgba(5,20,30,.55)", bordercolor="rgba(100,180,190,.2)", borderwidth=1),
        hoverlabel=dict(bgcolor="#0b2533", bordercolor="#58e1df", font=dict(color="#f0fbff")),
    )
    fig.update_xaxes(gridcolor="rgba(125,175,190,.13)", zerolinecolor="rgba(125,175,190,.2)")
    fig.update_yaxes(gridcolor="rgba(125,175,190,.13)", zerolinecolor="rgba(125,175,190,.2)")
    return fig

def candidate_3d(df, selected_id=None, raster_file=None):
    fig = go.Figure()
    surface_added = False

    # Optional true terrain layer from an uploaded GeoTIFF.
    if raster_file is not None and RASTERIO_AVAILABLE:
        try:
            content = raster_file.getvalue()
            with MemoryFile(content) as mem:
                with mem.open() as ds:
                    band = ds.read(1, masked=True)
                    # Downsample for browser performance while retaining spatial pattern.
                    step = max(1, int(max(band.shape) / 180))
                    arr = band[::step, ::step]
                    rows, cols = np.indices(arr.shape)
                    xs, ys = rasterio.transform.xy(
                        ds.transform, rows * step, cols * step, offset="center"
                    )
                    x = np.asarray(xs)
                    y = np.asarray(ys)
                    z = np.asarray(arr.filled(np.nan), dtype=float)
                    fig.add_trace(go.Surface(
                        x=x, y=y, z=z,
                        colorscale=[
                            [0.0, "#071c2a"], [0.25, "#0b4054"],
                            [0.55, "#147d91"], [0.8, "#55c5c0"], [1.0, "#d2e8d4"]
                        ],
                        opacity=0.88, showscale=True,
                        colorbar=dict(title="Raster<br>elevation", tickfont=dict(color="#d9edf2")),
                        name="Uploaded bathymetry raster",
                        hovertemplate="Lon/ X: %{x:.4f}<br>Lat / Y: %{y:.4f}<br>Raster value: %{z:.1f}<extra></extra>"
                    ))
                    surface_added = True
        except Exception as exc:
            st.warning(f"Could not render the uploaded GeoTIFF: {exc}")

    # Candidate points are always the actual archived candidate coordinates/depths.
    colors = df["Discovery_Score_pct"].astype(float)
    sizes = np.clip(np.sqrt(df["Area_km2"].astype(float)) * 2.3 + 7, 9, 34)
    for _, row in df.iterrows():
        selected = selected_id is not None and int(row["Feature_ID"]) == int(selected_id)
        fid = int(row["Feature_ID"])
        fig.add_trace(go.Scatter3d(
            x=[row["Longitude"]], y=[row["Latitude"]], z=[-row["Maximum_Depth_m"]],
            mode="markers+text",
            text=[f"F{fid}"], textposition="top center",
            marker=dict(
                size=float(sizes.loc[row.name]) if hasattr(sizes, "loc") else 13,
                color=[float(row["Discovery_Score_pct"])],
                colorscale="Teal",
                cmin=0, cmax=100,
                opacity=1.0,
                line=dict(color="#eaffff" if selected else "#67d9d6", width=2 if selected else 1),
                symbol="diamond" if selected else "circle",
                colorbar=None,
            ),
            name=f"Feature {fid}",
            customdata=[[row["Maximum_Depth_m"], row["Mean_Depth_m"], row["Area_km2"],
                         row["Stable_Fraction_pct"], row["Discovery_Score_pct"]]],
            hovertemplate=(
                "<b>Feature %{text}</b><br>Longitude: %{x:.5f}°<br>Latitude: %{y:.5f}°"
                "<br>Maximum depth: %{customdata[0]:,.1f} m"
                "<br>Mean depth: %{customdata[1]:,.1f} m"
                "<br>Area: %{customdata[2]:,.2f} km²"
                "<br>Stable fraction: %{customdata[3]:.1f}%"
                "<br>Priority score: %{customdata[4]:.2f}%<extra></extra>"
            ),
        ))

    fig.update_layout(
        scene=dict(
            xaxis_title="Longitude (°E)",
            yaxis_title="Latitude (°N)",
            zaxis_title="Depth below sea level (m)",
            bgcolor="rgba(0,0,0,0)",
            xaxis=dict(backgroundcolor="rgba(5,24,35,.4)", gridcolor="#234655", color="#a8c4cf"),
            yaxis=dict(backgroundcolor="rgba(5,24,35,.4)", gridcolor="#234655", color="#a8c4cf"),
            zaxis=dict(backgroundcolor="rgba(5,24,35,.4)", gridcolor="#234655", color="#a8c4cf"),
            aspectmode="manual",
            aspectratio=dict(x=1.35, y=1, z=0.8),
            camera=dict(eye=dict(x=1.65, y=1.55, z=1.25)),
        ),
        title=dict(
            text="3D candidate field" + (" + uploaded raster surface" if surface_added else " · measured candidate points only"),
            x=0.02, font=dict(size=17, color="#dffbff")
        ),
        showlegend=False,
    )
    return plotly_theme(fig, 650)

def rank_audit(leaderboard, simulated):
    if simulated is None:
        return None
    cols = list(simulated.columns)
    result = []
    for col in cols:
        try:
            fid = int(str(col).replace("Feature_", ""))
        except Exception:
            continue
        if fid not in leaderboard["Feature_ID"].astype(int).values:
            continue
        vals = pd.to_numeric(simulated[col], errors="coerce").dropna()
        lb = leaderboard.loc[leaderboard["Feature_ID"].astype(int) == fid].iloc[0]
        result.append({
            "Feature_ID": fid,
            "Raw median rank": float(vals.median()),
            "Raw P05": float(vals.quantile(.05)),
            "Raw P95": float(vals.quantile(.95)),
            "Raw top-3 frequency (%)": float((vals <= 3).mean() * 100),
            "Leaderboard median rank": float(lb["Median_Sensitivity_Rank"]) if "Median_Sensitivity_Rank" in lb else np.nan,
            "Leaderboard top-3 frequency (%)": float(lb["Top_3_Frequency_pct"]) if "Top_3_Frequency_pct" in lb else np.nan,
        })
    return pd.DataFrame(result)

audit = rank_audit(leader, ranks)
if audit is not None and not audit.empty:
    audit["Median rank agrees"] = np.isclose(
        audit["Raw median rank"], audit["Leaderboard median rank"], equal_nan=False
    )
    audit["Top-3 frequency agrees"] = np.isclose(
        audit["Raw top-3 frequency (%)"], audit["Leaderboard top-3 frequency (%)"], atol=0.11
    )

# ---------------------------------------------------------------------
# NOAA MARIANA TRENCH BATHYMETRY MAP
# ---------------------------------------------------------------------
NOAA_MARIANA_ERDDAP = "https://pae-paha.pacioos.hawaii.edu/erddap/griddap/ngdc_bathy_180m_mariana.csv"

@st.cache_data(ttl=86400, show_spinner=False)
def load_noaa_mariana_bathymetry(lat_min, lat_max, lon_min, lon_max):
    """Fetch a decimated subset of NOAA/NCEI's 180 m Mariana Trench DEM."""
    # ERDDAP grid dimensions are latitude, longitude. Stride 4 keeps the
    # interactive map responsive while retaining the regional bathymetric form.
    query = (
        f"elev[({lat_min}):4:({lat_max})]"
        f"[({lon_min}):4:({lon_max})]"
    )
    response = requests.get(
        NOAA_MARIANA_ERDDAP + "?" + query,
        timeout=(10, 90),
        headers={"User-Agent": "HADAL-FRONTIER-Research-Explorer/1.0"},
    )
    response.raise_for_status()
    frame = pd.read_csv(io.BytesIO(response.content), comment="#")
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    # ERDDAP CSV commonly includes coordinate columns plus the grid variable.
    lat_col = next((c for c in frame.columns if "latitude" in c), None)
    lon_col = next((c for c in frame.columns if "longitude" in c), None)
    elev_col = next((c for c in frame.columns if c == "elev" or "elevation" in c), None)
    if not all([lat_col, lon_col, elev_col]):
        raise ValueError(f"Unexpected NOAA ERDDAP columns: {list(frame.columns)}")
    frame = frame[[lat_col, lon_col, elev_col]].rename(
        columns={lat_col: "Latitude", lon_col: "Longitude", elev_col: "Elevation_m"}
    )
    for col in ["Latitude", "Longitude", "Elevation_m"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.dropna()
    if frame.empty:
        raise ValueError("NOAA returned no bathymetry cells for this map extent.")
    return frame

def noaa_bathymetry_map(df):
    # Pad the candidate footprint to show regional trench context.
    lat_min = round(float(df["Latitude"].min()) - 0.18, 3)
    lat_max = round(float(df["Latitude"].max()) + 0.18, 3)
    lon_min = round(float(df["Longitude"].min()) - 0.22, 3)
    lon_max = round(float(df["Longitude"].max()) + 0.22, 3)
    fig = go.Figure()
    bathy = load_noaa_mariana_bathymetry(lat_min, lat_max, lon_min, lon_max)
    pivot = bathy.pivot_table(
        index="Latitude", columns="Longitude", values="Elevation_m", aggfunc="mean"
    ).sort_index().sort_index(axis=1)
    fig.add_trace(go.Contour(
        x=pivot.columns.astype(float), y=pivot.index.astype(float), z=pivot.values,
        colorscale=[
            [0.0, "#061522"], [0.18, "#0a2b43"], [0.38, "#0b4964"],
            [0.62, "#147b91"], [0.82, "#36a6aa"], [1.0, "#b3d9d0"]
        ],
        contours=dict(showlines=True, coloring="heatmap", showlabels=True,
                      labelfont=dict(size=10, color="#e8fbff")),
        colorbar=dict(title="Elevation<br>(m; negative = depth)", tickfont=dict(color="#d9edf2")),
        hovertemplate="Latitude: %{y:.4f}°N<br>Longitude: %{x:.4f}°E<br>Elevation: %{z:,.1f} m<extra>NOAA/NCEI DEM</extra>",
        name="NOAA 180 m bathymetry",
    ))
    ordered = df.sort_values("Feature_ID")
    # This line is a visual connector between ranked candidate points only;
    # it does not represent a geological structure or survey track.
    fig.add_trace(go.Scatter(
        x=ordered["Longitude"], y=ordered["Latitude"], mode="lines",
        line=dict(color="#f4e7a1", width=2, dash="dot"),
        name="Candidate connector (visual guide)",
        hoverinfo="skip",
    ))
    fig.add_trace(go.Scatter(
        x=df["Longitude"], y=df["Latitude"], mode="markers+text",
        text=[f"F{int(v)}" for v in df["Feature_ID"]], textposition="top center",
        marker=dict(
            size=14, color=df["Discovery_Score_pct"], colorscale="Turbo",
            cmin=0, cmax=100, showscale=True,
            colorbar=dict(title="Priority<br>score (%)", x=1.12),
            line=dict(color="#ffffff", width=1.5), symbol="circle",
        ),
        customdata=np.column_stack([
            df["Maximum_Depth_m"], df["Discovery_Score_pct"], df["Area_km2"]
        ]),
        hovertemplate=(
            "<b>Feature %{text}</b><br>Latitude: %{y:.5f}°N<br>Longitude: %{x:.5f}°E"
            "<br>Maximum mapped depth: %{customdata[0]:,.1f} m"
            "<br>Priority score: %{customdata[1]:.2f}%"
            "<br>Mapped area: %{customdata[2]:,.2f} km²<extra></extra>"
        ),
        name="HADAL-AI candidate locations",
    ))
    fig.update_layout(
        title=dict(text="Mariana Trench · NOAA/NCEI 180 m bathymetry with HADAL-AI candidates", x=0.02),
        xaxis_title="Longitude (°E)", yaxis_title="Latitude (°N)",
        xaxis=dict(range=[lon_min, lon_max], dtick=0.1, showgrid=True,
                   gridcolor="rgba(210,240,245,.22)", ticksuffix="°E"),
        yaxis=dict(range=[lat_min, lat_max], dtick=0.1, showgrid=True,
                   gridcolor="rgba(210,240,245,.22)", ticksuffix="°N", scaleanchor="x", scaleratio=1),
        legend=dict(orientation="h", y=-0.18),
        margin=dict(l=20, r=120, t=60, b=70), height=680,
    )
    return plotly_theme(fig, 680), bathy

# ---------------------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="section-label">EXPEDITION CONTROL</div>', unsafe_allow_html=True)
    st.markdown("## HADAL FRONTIER")
    st.caption("Research interface · RA3 data release")
    st.divider()

    ids = leader["Feature_ID"].astype(int).tolist()
    selected_id = st.selectbox(
        "Inspect candidate feature",
        ids,
        format_func=lambda x: f"Feature {x} · Priority #{int(leader.loc[leader.Feature_ID.astype(int)==x, 'Research_Priority'].iloc[0]) if 'Research_Priority' in leader else x}"
    )
    selected = leader.loc[leader["Feature_ID"].astype(int) == int(selected_id)].iloc[0]

    st.markdown("**Optional: actual bathymetry surface**")
    raster_upload = st.file_uploader(
        "Upload a GeoTIFF (.tif / .tiff)",
        type=["tif", "tiff"],
        help="RA3 contains candidate results but not the underlying bathymetry raster. Upload the original georeferenced GEBCO/NOAA raster to render a real continuous seafloor surface."
    )
    if raster_upload and not RASTERIO_AVAILABLE:
        st.warning("Install rasterio from requirements.txt to enable GeoTIFF terrain rendering.")

    st.divider()
    st.markdown('<span class="tag">5 CANDIDATES</span><span class="tag">1,000 SIMULATIONS</span>', unsafe_allow_html=True)
    st.caption("All candidate measurements and scores are loaded from your RA3 archive.")

# ---------------------------------------------------------------------
# HERO
# ---------------------------------------------------------------------
st.markdown("""
<div class="hero">
  <div class="kicker">MARINE GEOSPATIAL INTELLIGENCE / RESEARCH RELEASE 03</div>
  <div class="hero-title">THE HADAL<br>FRONTIER</div>
  <div class="hero-sub">
    An explainable candidate-prioritisation system for extreme-depth
    bathymetric features in the Mariana region. Explore measured candidate
    locations, inspect the scoring evidence, and audit the sensitivity
    experiments behind the ranking.
  </div>
  <div style="margin-top:17px">
    <span class="tag">HADAL-AI</span><span class="tag">3D SPATIAL EXPLORER</span>
    <span class="tag">UNCERTAINTY-AWARE</span><span class="tag">RA3</span>
  </div>
</div>
""", unsafe_allow_html=True)

# Header metrics
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Candidate features", f"{len(leader)}")
m2.metric("Deep threshold", "10,000 m")
m3.metric("Deepest mapped point", f"{leader['Maximum_Depth_m'].max():,.1f} m")
m4.metric("Weight simulations", f"{len(weights):,}" if weights is not None else "—")
m5.metric("Top priority score", f"{leader['Discovery_Score_pct'].max():.2f}%")

st.markdown("<br>", unsafe_allow_html=True)

tab_expedition, tab_map, tab_candidate, tab_robustness, tab_method, tab_archive = st.tabs([
    "◈  Expedition view",
    "⌖  NOAA trench map",
    "◎  Candidate laboratory",
    "⌁  Robustness & audit",
    "▤  Methodology",
    "▧  Archive & provenance",
])

# ---------------------------------------------------------------------
# TAB 1: 3D EXPEDITION
# ---------------------------------------------------------------------
with tab_expedition:
    left, right = st.columns([1.75, 1], gap="large")
    with left:
        st.markdown('<div class="section-label">01 / SPATIAL FIELD</div>', unsafe_allow_html=True)
        st.plotly_chart(
            candidate_3d(leader, selected_id=selected_id, raster_file=raster_upload),
            use_container_width=True,
            config={"displaylogo": False, "scrollZoom": True}
        )
        if raster_upload is None:
            st.info(
                "3D view uses the actual archived candidate coordinates and maximum depths. "
                "It is a spatial point-field, not a reconstructed continuous seafloor. "
                "Upload the original georeferenced bathymetry GeoTIFF in the sidebar to add a measured terrain surface."
            )
    with right:
        st.markdown('<div class="section-label">02 / SELECTED TARGET</div>', unsafe_allow_html=True)
        st.markdown(f"### Feature {int(selected['Feature_ID'])}")
        st.markdown(f'<span class="tag">PRIORITY #{int(selected["Research_Priority"])}</span>', unsafe_allow_html=True)
        st.metric("Maximum mapped depth", f"{selected['Maximum_Depth_m']:,.1f} m")
        st.metric("Discovery-priority score", f"{selected['Discovery_Score_pct']:.2f}%")
        st.metric("Stable-area fraction", f"{selected['Stable_Fraction_pct']:.2f}%")
        st.markdown('<div class="panel"><div class="section-label">SCIENTIFIC READOUT</div>', unsafe_allow_html=True)
        st.write(interpretation(selected))
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="section-label">03 / CANDIDATE REGISTER</div>', unsafe_allow_html=True)
    display_cols = [
        "Research_Priority", "Feature_ID", "Latitude", "Longitude",
        "Maximum_Depth_m", "Area_km2", "Stable_Fraction_pct",
        "NOAA_GEBCO_MAE_m", "Discovery_Score_pct"
    ]
    display_cols = [c for c in display_cols if c in leader.columns]
    st.dataframe(
        leader[display_cols].rename(columns={
            "Research_Priority":"Priority", "Feature_ID":"Feature",
            "Latitude":"Latitude (°N)", "Longitude":"Longitude (°E)",
            "Maximum_Depth_m":"Maximum depth (m)", "Area_km2":"Area (km²)",
            "Stable_Fraction_pct":"Stable area (%)",
            "NOAA_GEBCO_MAE_m":"NOAA–GEBCO MAE (m)",
            "Discovery_Score_pct":"Priority score (%)"
        }).style.format(precision=3),
        use_container_width=True, hide_index=True
    )

# ---------------------------------------------------------------------
# TAB 2: NOAA BATHYMETRY + CANDIDATE OVERLAY
# ---------------------------------------------------------------------
with tab_map:
    st.markdown('<div class="section-label">04 / REAL BATHYMETRY + PROJECT COORDINATES</div>', unsafe_allow_html=True)
    st.markdown("### Mariana Trench · geographic candidate overlay")
    st.write(
        "The background is fetched from NOAA/NCEI's Mariana Trench 180 m bathymetric DEM. "
        "Your archived HADAL-AI latitude/longitude points are overlaid on the depth field. "
        "The dotted connector simply links candidate markers in Feature ID order; it is not a measured track or geological boundary."
    )
    try:
        map_fig, noaa_grid = noaa_bathymetry_map(leader)
        st.plotly_chart(map_fig, use_container_width=True, config={"displaylogo": False, "scrollZoom": True})
        st.caption(
            f"NOAA/NCEI Mariana Trench DEM · 6 arc-second (~180 m) native grid; "
            f"display fetched at every fourth grid cell for responsiveness · {len(noaa_grid):,} cells shown."
        )
        st.markdown("#### Candidate coordinates")
        st.dataframe(
            leader[["Feature_ID", "Latitude", "Longitude", "Maximum_Depth_m", "Discovery_Score_pct"]]
            .rename(columns={"Feature_ID":"Feature", "Latitude":"Latitude (°N)",
                             "Longitude":"Longitude (°E)", "Maximum_Depth_m":"Maximum mapped depth (m)",
                             "Discovery_Score_pct":"Priority score (%)"})
            .style.format(precision=4),
            use_container_width=True, hide_index=True,
        )
        st.info(
            "The NOAA background is a regional bathymetric model, not a photograph. "
            "The candidate depths and scores in the hover labels remain the values archived by HADAL-AI; "
            "they are not silently replaced by values sampled from this display grid."
        )
    except Exception as exc:
        st.error("The NOAA bathymetry layer could not be loaded right now.")
        st.write(f"Details: {exc}")
        st.markdown("You can still inspect the project coordinates in the Expedition view. The map retries automatically on a later app rerun.")

# ---------------------------------------------------------------------
# TAB 2: CANDIDATE LAB
# ---------------------------------------------------------------------
with tab_candidate:
    st.markdown('<div class="section-label">04 / FEATURE DIAGNOSTICS</div>', unsafe_allow_html=True)
    a, b, c, d = st.columns(4)
    a.metric("Mean depth", f"{selected['Mean_Depth_m']:,.1f} m")
    b.metric("Mapped footprint", f"{selected['Area_km2']:,.2f} km²")
    c.metric("Stable footprint", f"{selected['Stable_Area_km2']:,.2f} km²" if "Stable_Area_km2" in selected else "—")
    d.metric("Cross-product MAE", f"{selected['NOAA_GEBCO_MAE_m']:.2f} m")

    st.markdown("### Where does the priority score come from?")
    score_fields = [
        ("Depth", "Depth_Score"),
        ("Persistence", "Stability_Score"),
        ("Area", "Area_Score"),
        ("Morphology", "Morphology_Score"),
        ("Cross-product agreement", "Agreement_Score"),
    ]
    score_df = pd.DataFrame([
        {"Criterion": label, "Normalised component": float(selected[col])}
        for label, col in score_fields if col in selected and pd.notna(selected[col])
    ])
    fig_score = px.bar(
        score_df, x="Normalised component", y="Criterion", orientation="h",
        text=score_df["Normalised component"].map(lambda v: f"{v:.2f}"),
        color="Normalised component",
        color_continuous_scale=["#12394c", "#1a8794", "#65e1d8"],
        range_x=[0, 1],
    )
    fig_score.update_traces(textposition="outside", cliponaxis=False)
    fig_score.update_layout(coloraxis_showscale=False, yaxis=dict(autorange="reversed"))
    st.plotly_chart(plotly_theme(fig_score, 350), use_container_width=True)

    st.markdown("### Morphometric context across candidates")
    morph_cols = st.columns(2)
    with morph_cols[0]:
        f = px.scatter(
            leader, x="Mean_Slope_deg", y="Mean_Local_Relief_m",
            size="Area_km2", color="Discovery_Score_pct",
            hover_name=leader["Feature_ID"].map(lambda x: f"Feature {int(x)}"),
            color_continuous_scale="Teal",
            labels={"Mean_Slope_deg":"Mean slope (°)", "Mean_Local_Relief_m":"Mean local relief (m)",
                    "Discovery_Score_pct":"Priority score (%)", "Area_km2":"Area (km²)"}
        )
        st.plotly_chart(plotly_theme(f, 410), use_container_width=True)
    with morph_cols[1]:
        f2 = px.scatter(
            leader, x="Maximum_Depth_m", y="Stable_Fraction_pct",
            size="Area_km2", color="Discovery_Score_pct",
            hover_name=leader["Feature_ID"].map(lambda x: f"Feature {int(x)}"),
            color_continuous_scale="Teal",
            labels={"Maximum_Depth_m":"Maximum depth (m)", "Stable_Fraction_pct":"Stable area (%)",
                    "Discovery_Score_pct":"Priority score (%)", "Area_km2":"Area (km²)"}
        )
        st.plotly_chart(plotly_theme(f2, 410), use_container_width=True)

    st.markdown("### Interpretation")
    st.markdown(f'<div class="panel">{interpretation(selected)}</div>', unsafe_allow_html=True)
    st.caption("Component values are the archived normalised scores. The methodology file supplies the nominal weighting scheme; component scores are not independent probabilities.")

# ---------------------------------------------------------------------
# TAB 3: ROBUSTNESS + RAW AUDIT
# ---------------------------------------------------------------------
with tab_robustness:
    st.markdown('<div class="section-label">05 / WEIGHT UNCERTAINTY</div>', unsafe_allow_html=True)
    if weights is not None:
        st.write(
            f"The archive contains **{len(weights):,} weight vectors** across five scoring dimensions. "
            "These describe the sampled weighting configurations, not 1,000 independent geological observations."
        )
        weight_cols = [c for c in weights.columns if pd.api.types.is_numeric_dtype(weights[c])]
        weight_long = weights[weight_cols].melt(var_name="Criterion", value_name="Sampled weight")
        wf = px.violin(
            weight_long, x="Criterion", y="Sampled weight",
            box=True, points=False, color="Criterion",
            color_discrete_sequence=["#52d9d4","#2687a0","#8a9fce","#c58fbd","#83b9a1"]
        )
        wf.update_layout(showlegend=False)
        st.plotly_chart(plotly_theme(wf, 430), use_container_width=True)

        st.markdown("#### Weight-vector summary")
        summary = weights[weight_cols].describe(percentiles=[.05,.5,.95]).T.reset_index(names="Criterion")
        st.dataframe(summary.style.format(precision=3), use_container_width=True, hide_index=True)
    else:
        st.warning("WEIGHT_SENSITIVITY_EXPERIMENTS.csv is missing.")

    st.divider()
    st.markdown('<div class="section-label">06 / REPRODUCIBILITY AUDIT</div>', unsafe_allow_html=True)
    if audit is not None and not audit.empty:
        mismatch = audit[
            (~audit["Median rank agrees"]) | (~audit["Top-3 frequency agrees"])
        ]
        if len(mismatch):
            st.error(
                f"ARCHIVE CONSISTENCY WARNING: {len(mismatch)} of {len(audit)} candidate records "
                "do not agree between SIMULATED_RANKINGS.csv and the sensitivity summary stored in the leaderboard."
            )
            st.write(
                "The table below independently recalculates rank statistics from the raw 1,000-row "
                "SIMULATED_RANKINGS.csv and compares them with the leaderboard fields. "
                "Use the raw file and leaderboard as separate archived outputs until the source notebook is reconciled."
            )
        else:
            st.success("Raw simulated ranks agree with the leaderboard sensitivity summary.")
        st.dataframe(audit.style.format(precision=2), use_container_width=True, hide_index=True)

        if ranks is not None:
            st.markdown("#### Raw simulated rank distributions")
            raw_long = ranks.melt(var_name="Candidate", value_name="Rank")
            raw_long["Candidate"] = raw_long["Candidate"].str.replace("_", " ", regex=False)
            box = px.box(
                raw_long, x="Candidate", y="Rank", points="outliers",
                color="Candidate", color_discrete_sequence=["#55d9d3","#2d9bb0","#7794c4","#c58fbd","#80b59b"]
            )
            box.update_yaxes(autorange="reversed", dtick=1)
            box.update_layout(showlegend=False)
            st.plotly_chart(plotly_theme(box, 390), use_container_width=True)
    else:
        st.warning("SIMULATED_RANKINGS.csv is missing; raw rank audit is unavailable.")

    st.info(
        "Sensitivity frequencies quantify ranking behaviour under the supplied simulated weights. "
        "They are not probabilities that a candidate is geologically real, nor confidence intervals on depth."
    )

# ---------------------------------------------------------------------
# TAB 4: METHOD
# ---------------------------------------------------------------------
with tab_method:
    st.markdown('<div class="section-label">07 / SCIENTIFIC METHOD</div>', unsafe_allow_html=True)
    st.markdown("### Explainable candidate prioritisation")
    if methodology:
        st.code(methodology, language="text")
    else:
        st.warning("RESEARCH_METHODOLOGY.txt is not present in the archive.")

    st.markdown("### How to read the evidence")
    st.markdown("""
    <div class="panel">
      <b>Depth</b><br><span class="small-muted">Ranks the extreme-depth signal relative to the candidate set and configured threshold.</span><br><br>
      <b>Persistence</b><br><span class="small-muted">Represents the stable fraction of a candidate's mapped footprint under the project's persistence procedure.</span><br><br>
      <b>Area</b><br><span class="small-muted">Represents the mapped footprint, not a direct measure of geological importance.</span><br><br>
      <b>Morphology</b><br><span class="small-muted">Uses the project's local-relief / morphology component to distinguish terrain structure.</span><br><br>
      <b>Cross-product agreement</b><br><span class="small-muted">Compares the NOAA and GEBCO products. Agreement is not automatically independent validation because products can share source observations or processing lineage.</span>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Scientific limitations")
    st.warning("""
    The archived results identify **candidate features for follow-up**, not newly confirmed geological discoveries.
    Independent validation would require inspecting source-data lineage, survey coverage, resolution, vertical reference,
    artefacts, and ideally independent high-resolution bathymetric observations.
    """)

# ---------------------------------------------------------------------
# TAB 5: ARCHIVE / PROVENANCE
# ---------------------------------------------------------------------
with tab_archive:
    st.markdown('<div class="section-label">08 / RELEASE CONTENTS</div>', unsafe_allow_html=True)
    artifacts = [
        ("HADAL_AI_DISCOVERY_LEADERBOARD.csv", "Five candidate records with coordinates, morphometry, component scores and supplied sensitivity summary."),
        ("SIMULATED_RANKINGS.csv", "1,000 sampled rank permutations / rank assignments for five candidate features."),
        ("WEIGHT_SENSITIVITY_EXPERIMENTS.csv", "1,000 sampled weight vectors across five scoring dimensions."),
        ("RESEARCH_METHODOLOGY.txt", "Threshold, nominal weights, simulation count, seed and interpretation caveat."),
        ("HADAL_AI_RESEARCH_DASHBOARD.png", "Static research dashboard image generated by the project."),
    ]
    for name, desc in artifacts:
        exists = locate(name) is not None
        st.markdown(
            f'<div class="panel"><b>{name}</b> '
            f'<span class="tag">{"PRESENT" if exists else "MISSING"}</span><br>'
            f'<span class="small-muted">{desc}</span></div>',
            unsafe_allow_html=True
        )

    if DASHBOARD_PATH:
        st.markdown("### Original HADAL-AI research dashboard")
        st.image(str(DASHBOARD_PATH), use_container_width=True)

    st.markdown("### Export current tables")
    csv_bytes = leader.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download candidate leaderboard CSV",
        data=csv_bytes,
        file_name="HADAL_AI_DISCOVERY_LEADERBOARD.csv",
        mime="text/csv",
        use_container_width=True
    )
    if audit is not None:
        st.download_button(
            "Download raw ranking audit CSV",
            data=audit.to_csv(index=False).encode("utf-8"),
            file_name="HADAL_AI_RAW_RANK_AUDIT.csv",
            mime="text/csv",
            use_container_width=True
        )

st.divider()
st.markdown(
    '<div style="text-align:center;color:#72909d;font:11px DM Mono,monospace;letter-spacing:.12em">'
    'THE HADAL FRONTIER · HADAL-AI · RESEARCH EXPLORER · RA3'
    '</div>',
    unsafe_allow_html=True
)
