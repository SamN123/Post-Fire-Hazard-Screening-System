# Post Fire Hazard Hotspot Screening System

A Python based Geographic Information System (GIS) application for identifying potential post fire hazard locations. The system combines Monitoring Trends in Burn Severity (MTBS) burn severity classifications with USGS elevation data to identify regions where severe burn conditions and steep terrain overlap.

The completed application includes a desktop client interface, GIS processing pipeline and MySQL database for storing and managing analysis records.
**Note:** This application was originally developed as a Senior Design project. The MySQL database retains the name `senior_design` from its initial development.

**Project Status:** The application has been implemented and tested using six wildfire datasets. The GIS pipeline, database, client authentication and GUI integration are complete.

## Project Objectives

- Process MTBS wildfire rasters and USGS digital elevation models (DEMs).
- Calculate terrain slope and align it with the wildfire raster grid.
- Identify potential hotspot locations based on burn severity and slope conditions.
- Generate georeferenced output rasters, maps and numerical results.
- Provide a client interface for running analyses and viewing saved results.
- Implement a MySQL database for managing client, wildfire and analysis records.

## Current Capabilities

- Client registration and password authentication.
- Desktop interface developed using PySide6.
- Wildfire registration and selection.
- Selection of MTBS burn severity and USGS elevation GeoTIFF files.
- Input validation for coordinate systems, geographic overlap and raster compatibility.
- DEM reprojection to a 10 m processing grid and terrain slope calculations.
- Alignment of terrain slope data with the MTBS raster grid.
- Hotspot classification, connected region counts and acreage statistics.
- Three generated maps for each analysis: terrain slope, burn severity and Hotspot Location.
- Interactive map viewer with zoom and pan controls.
- MySQL storage of completed analysis records and calculated results.
- Dashboard and results explorer for viewing previous analyses.
- Deletion of saved analysis records through the client interface.

## Methodology

1. **Select inputs.** Choose an MTBS classified burn severity GeoTIFF and a corresponding USGS elevation dataset.
2. **Validate coverage.** Check the raster coordinate systems, geographic overlap and input data.
3. **Prepare elevation.** Reproject the DEM onto a 10 m grid with a margin for terrain slope calculations.
4. **Calculate slope.** Apply the 3 × 3 Horn slope calculation and express the resulting slope values in degrees.
5. **Align datasets.** Average the calculated slope onto the MTBS raster grid and verify that valid wildfire pixels have corresponding elevation coverage.
6. **Classify potential hotspots.** Identify pixels that satisfy both conditions:
   - MTBS burn severity class **3 or 4**.
   - Terrain slope of **at least 23°**.
7. **Calculate results.** Determine hotspot acreage, percent coverage, slope statistics and connected hotspot regions.
8. **Generate outputs.** Save the processed rasters and PNG maps. The desktop application also stores the completed analysis results in MySQL.

The smoothed hotspot overlay is used for map presentation only. The underlying hotspot classification raster and statistics are calculated without smoothing.

## Example Analysis: Stagecoach Fire (2020)

The three maps below show how terrain slope and burn severity data are used to identify potential hotspot locations.

### Terrain Slope

![Stagecoach Fire terrain slope map](docs/images/stagecoach_slope.png)

### MTBS Burn Severity

![Stagecoach Fire burn severity map](docs/images/stagecoach_burn_severity.png)

### Hotspot Location

![Stagecoach Fire hotspot map](docs/images/stagecoach_hotspots.png)

For Stagecoach, the pipeline identified **7,362 hotspot pixels**, covering approximately **1,637.27 acres**, or **21.24%** of the analyzed area.

## Six Wildfire Test Results

| Wildfire | Analyzed Area (acres) | Hotspot Area (acres) | Hotspot Coverage | Hotspot Clusters |
|---|---:|---:|---:|---:|
| Garden (2017) | 1,484.49 | 66.27 | 4.46% | 14 |
| Caldwell (2017) | 1,519.85 | 174.36 | 11.47% | 55 |
| French (2021) | 27,322.99 | 6,282.21 | 22.99% | 1,240 |
| Highway (2017) | 1,692.65 | 12.45 | 0.74% | 13 |
| Peak (2021) | 2,315.35 | 271.77 | 11.74% | 130 |
| Stagecoach (2020) | 7,709.09 | 1,637.27 | 21.24% | 485 |

All six wildfire datasets completed processing successfully.

The Garden dataset was also used for comparison against the original reference outputs. The hotspot classification and aligned slope raster values matched the reference results exactly.

Additional application testing covered client authentication, GUI navigation, input validation, error handling and MySQL database operations.

## Repository Layout

```text
.
├── .gitignore
├── README.md
├── requirements.txt
├── run_wildfire_analysis.pyw
├── docs/
│   └── images/
│       ├── stagecoach_slope.png
│       ├── stagecoach_burn_severity.png
│       └── stagecoach_hotspots.png
├── sql/
│   └── schema.sql
└── src/
    ├── app_config.py
    ├── controller.py
    ├── database.py
    ├── gui.py
    └── pipeline_select.py
```

The `Elevation/`, `Wildfires/` and `Results/` folders are stored locally and excluded from Git because the source datasets and generated raster files can be large.

Selected example maps are included under `docs/images/`.

## Setup and Usage

### Requirements

- Windows operating system.
- Python 3 with the required packages.
- MySQL Server.
- MTBS classified burn severity GeoTIFF data.
- USGS elevation GeoTIFF data covering the selected wildfire.

### Install Python Dependencies

From the repository root, run:

```bash
python -m pip install -r requirements.txt
python -m pip install PySide6
```

The separate PySide6 command is required until PySide6 is added to `requirements.txt`.

### Configure MySQL

Open MySQL Workbench and execute:

`sql/schema.sql`

This creates the `senior_design` database with three tables:

- **Client:** Client account information and password hashes.
- **Wildfire:** Registered wildfire information.
- **Analysis:** Analysis records, calculated results and output locations.

The database uses primary keys, foreign keys and integrity constraints to maintain relationships between records.

### Run the Desktop Application

Open the following file on Windows:

`run_wildfire_analysis.pyw`

On the first launch, configure the MySQL connection using the database setup screen.

After a successful connection, register a client account or sign in.

To run an analysis:

1. Select **New Analysis** from the dashboard.
2. Choose or register a wildfire.
3. Select the burn severity and elevation GeoTIFF files.
4. Review the selected datasets.
5. Run the analysis.
6. View the generated maps and numerical results.

Completed analyses are saved in MySQL and can be opened again through **My Results**.

### Command Line Pipeline

The GIS processing pipeline can also be run independently of the desktop application:

```bash
python src/pipeline_select.py
```

The command line workflow selects an MTBS dataset from the local `Wildfires/` directory and uses the single DEM stored under `Elevation/`.

### Generated Files

Desktop application results are written to separate folders under `Results/WildfireAnalysis/`.

Each completed analysis generates:

- `elevation_10m.tif`
- `slope_10m.tif`
- `slope_30m.tif`
- `hotspots.tif`
- `slope_map.png`
- `burn_severity_map.png`
- `hotspot_map_smooth.png`

Deleting an analysis through the GUI removes its MySQL record but retains the generated files on the local computer.

## Development Roadmap

| Phase | Work | Status |
|---|---|---|
| 1. GIS Pipeline | Input handling, terrain processing, hotspot classification, maps and statistics | Completed |
| 2. Multi Fire Testing | Process six MTBS datasets and compare numerical and raster results | Completed |
| 3. Database Design | Develop MySQL tables, relationships and integrity constraints | Completed |
| 4. Database Implementation | Store client, wildfire and analysis records | Completed |
| 5. GUI Development | Build client registration, dashboard, analysis workflow and results viewer | Completed |
| 6. Application Integration | Connect the desktop interface, GIS pipeline and MySQL database | Completed |
| 7. Verification and Validation | Test major system functions, data processing and saved records | Completed |

## Limitations and Future Work

- The hotspot classification currently uses burn severity and terrain slope. Additional environmental variables could be included in future versions.
- Processing larger geographic datasets could be improved through additional optimization and geographic tiling.
- Packaging the application as a standalone Windows executable would simplify installation and distribution.
- Independent comparison with historical erosion and hazard records would provide additional validation of the results.
- A browser based version could improve accessibility without requiring a local desktop installation.

## Data Sources

- [Monitoring Trends in Burn Severity (MTBS)](https://www.mtbs.gov/) — Classified wildfire burn severity data.
- [U.S. Geological Survey (USGS)](https://www.usgs.gov/) — Digital elevation data.

Source datasets are not redistributed in this repository. Users must obtain suitable geographic datasets from the original providers.
