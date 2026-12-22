# THE HADAL FRONTIER 🌊
### Bathymetric analysis and AI-assisted deep-seafloor exploration

[![Open the Streamlit app](https://img.shields.io/badge/Live%20app-Open%20HADAL%20FRONTIER-0b8793?style=for-the-badge)](https://hadalfrontier-dwmzsd57yf75hbvecqxdji.streamlit.app/)

**Live application:** https://hadalfrontier-dwmzsd57yf75hbvecqxdji.streamlit.app/

## Project purpose

The Hadal Frontier is a student research project about analysing the deep seafloor around the Mariana Trench using bathymetric data and computational methods.

The main question is:

> **How reliably can we identify and compare extremely deep seafloor regions when bathymetric datasets, grid resolution and measurement uncertainty are taken into account?**

I explored this by comparing NOAA and GEBCO bathymetry, checking extreme depth values, studying how resolution changes the results, mapping connected deep regions, and building an explainable system that ranks candidate regions for further investigation.

The project is a computational analysis and candidate-prioritisation study. It does not claim to have confirmed new geological formations.

## Research workflow

1. **Bathymetry comparison** – compare NOAA and GEBCO depth grids over the Mariana region.
2. **Data quality checks** – inspect extreme values and apply a despiking step before making the common-grid comparison.
3. **Resolution experiments** – aggregate the NOAA grid at different factors and measure how much local relief and maximum depth are lost.
4. **Terrain analysis** – calculate slope, curvature and local relief.
5. **Basin analysis** – identify connected regions at several depth thresholds and compare their areas and deepest points.
6. **Pressure estimates** – use TEOS-10 seawater calculations to estimate pressure at selected extreme-depth points.
7. **Uncertainty analysis** – use Monte Carlo and spatial-robustness experiments to test how selected results respond to modelled disagreement.
8. **HADAL-AI** – extract candidate regions deeper than 10,000 m and rank them using an explainable weighted score.

## Main findings

### 1. NOAA and GEBCO do not give identical deepest points

- The deepest GEBCO grid value in the analysis was **10,931 m**.
- The deepest raw NOAA value was approximately **11,055 m**.
- After the NOAA despiking step, its deepest value was approximately **11,028 m**.
- The raw NOAA deepest pixel was about **43 km** from the GEBCO deepest point. At that NOAA location, the GEBCO grid showed approximately **7,062 m**.

This large local difference is why the most extreme pixel should be checked rather than automatically accepted as the true deepest point.

On the common comparison grid, after despiking, there were **357,871 paired valid cells**. The comparison gave a **29.28 m MAE**, **45.33 m RMSE**, and **-5.23 m mean bias**. Before despiking, the RMSE was **49.15 m**.

These are differences between two bathymetric products, not errors measured against independent ground truth.

### 2. Grid resolution changes what can be seen

In the 5×5 aggregation experiment, the median relief hidden within an averaged cell was approximately **61.4 m**, and the 95th percentile was approximately **196.3 m**.

The deepest value also became about **105 m shallower** after 5×5 aggregation. Coarser grids can therefore smooth out local terrain variation and change the measured extreme.

### 3. Deep-basin patterns were compared across resolutions

The basin atlas contains:

- **6 bathymetric grids**
- **224 basin records**
- **101 corrected merge events**
- **24 significant merge events**
- **11 exported tables**
- **5 exported figures**

At the 10,000 m threshold, the largest GEBCO basin covered approximately **838.26 km²**. The largest NOAA 5×5 basin covered approximately **834.69 km²**.

The basin analysis also compared areas, excess volume, connectivity and deepest-point locations at different thresholds and resolutions.

### 4. Pressure at extreme depth

Using TEOS-10, the estimated sea pressure at the GEBCO deepest grid point (10,931 m) was approximately **112.693 MPa**. This is a model-based seawater pressure estimate, not a direct pressure-sensor measurement.

### 5. Uncertainty and spatial robustness

The uncertainty workflow included **200 Monte Carlo simulations**. In that experiment, the basin-detection frequency was **100%**, and the median largest-basin area was approximately **836.37 km²** (5th–95th percentile: approximately **833.01–839.32 km²**).

The spatial robustness step identified:

- **3,826 stable-core pixels**
- **806 uncertain pixels**
- **1.07% stable-core coverage** of the valid analysis pixels

These values describe the behaviour of the project's analysis under its tested assumptions. They are not probabilities that a geological feature exists.

### 6. HADAL-AI candidate ranking

Using a **10,000 m depth threshold**, the discovery workflow extracted **five candidate regions**.

The packaged leaderboard places **Feature 6** first, with:

| Leaderboard measurement | Feature 6 |
|---|---:|
| Maximum mapped depth | 10,923.40 m |
| Mean depth | 10,370.98 m |
| Mapped area | 834.69 km² |
| Stable area | 780.18 km² |
| Stable-area fraction | 93.47% |
| NOAA–GEBCO MAE | 43.73 m |
| Composite priority score | 90.04% |

The score uses five weighted criteria:

| Criterion | Nominal weight |
|---|---:|
| Depth | 30% |
| Persistence | 30% |
| Area | 20% |
| Local relief / morphology | 15% |
| Cross-dataset agreement | 5% |

The score is a ranking aid. It is not a probability, and a high score does not confirm a new geological feature.

> **Reproducibility note:** The packaged RA3 files currently contain a ranking inconsistency that the app's audit tab detects. The leaderboard records Feature 6 as rank 1 and gives it a 100% top-three frequency. However, the packaged `SIMULATED_RANKINGS.csv` assigns Feature 6 rank 4 in all 1,000 rows and Feature 4 rank 1 in all 1,000 rows. The raw ranking file therefore does not reproduce the leaderboard's sensitivity summary. Treat the sensitivity claims as provisional until these archived outputs are reconciled. The app displays this discrepancy rather than hiding it.

## Explore the interactive application

**[Open THE HADAL FRONTIER on Streamlit](https://hadalfrontier-dwmzsd57yf75hbvecqxdji.streamlit.app/)**

The app is organised into six sections:

- **Expedition view** – explore the 3D candidate point field, select a feature, read its measurements and view the candidate register. By default, this is a 3D plot of candidate coordinates and depths, not a continuous seafloor reconstruction. An optional georeferenced GeoTIFF upload can add a raster terrain surface.
- **NOAA trench map** – view a regional NOAA/NCEI Mariana Trench bathymetry layer with the archived candidate coordinates overlaid. The dotted line only connects candidate markers in Feature ID order; it is not a survey track or geological boundary.
- **Candidate laboratory** – inspect a selected feature's depth, area, stable footprint, NOAA–GEBCO difference, score components and morphometric comparisons.
- **Robustness & audit** – inspect the sampled weight distributions, simulated rank distributions and the consistency check between the raw ranking file and leaderboard.
- **Methodology** – read the scoring weights, threshold and explanations of the evidence and limitations.
- **Archive & provenance** – check which research files are included, view the static dashboard and download the leaderboard and raw ranking audit.

The NOAA map needs an internet connection to retrieve its bathymetry layer. If the service is unavailable, the rest of the application can still be explored. The optional GeoTIFF surface requires a georeferenced raster and Rasterio.

## Demo

![THE HADAL FRONTIER application demo](https://github.com/amnafatimaa6-ops/Hadal_Frontier/blob/main/THEHADALFRONTIERdemo3.gif?raw=true)

[Open the demo GIF on GitHub](https://github.com/amnafatimaa6-ops/Hadal_Frontier/blob/main/THEHADALFRONTIERdemo3.gif)

## Data and methods

The project compares NOAA/NCEI and GEBCO bathymetric products. The interactive NOAA map retrieves the Mariana Trench 6-arc-second (approximately 180 m) bathymetric DEM through ERDDAP and displays a decimated subset for responsiveness.

- [NOAA/NCEI Mariana Trench DEM metadata](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ngdc.mgg.dem%3A4870)
- [NOAA/NCEI Mariana Trench DEM via ERDDAP](https://pae-paha.pacioos.hawaii.edu/erddap/griddap/ngdc_bathy_180m_mariana.html)

The NOAA DEM is intended for research visualisation and is not suitable for navigation.

## Technology

- Python
- NumPy and Pandas
- Xarray and SciPy
- Rasterio
- GSW (TEOS-10)
- Plotly
- Streamlit
- Requests

## Run locally

1. Clone or download this repository.
2. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Keep `app.py`, `requirements.txt` and the complete `data/` folder together.
4. Start the application:
   ```bash
   streamlit run app.py
   ```

## Repository contents

```text
Hadal_Frontier/
├── app.py
├── requirements.txt
├── README.md
└── data/
    ├── HADAL_AI_DISCOVERY_LEADERBOARD.csv
    ├── SIMULATED_RANKINGS.csv
    ├── WEIGHT_SENSITIVITY_EXPERIMENTS.csv
    ├── RESEARCH_METHODOLOGY.txt
    ├── HADAL_AI_RESEARCH_DASHBOARD.png
    └── MANIFEST.json
```

## Limitations

- NOAA and GEBCO are bathymetric products, not independent ground-truth surveys.
- Grid resolution, data processing and source coverage affect measured depths and terrain features.
- The app's default 3D view plots candidate points; a continuous terrain surface appears only when a suitable GeoTIFF is uploaded.
- The NOAA map is a regional data visualisation, not a photograph or a navigation chart.
- The candidate ranking is a prioritisation result, not geological confirmation.
- The current RA3 ranking-file mismatch must be resolved before presenting the simulated ranking stability as a verified result.

---

*THE HADAL FRONTIER is an independent student research project exploring how data analysis, geospatial methods and uncertainty-aware computation can help us study some of the deepest parts of the ocean.*
