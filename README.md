# CrowdSense---Urban-Node-Selection
A node optimization model based on the spatiotemporal characteristics  of the road network for urban traffic mobile crowd sensing

## Prerequisites

- **Operating System:** Windows 10/11 (PowerShell)
- **Python:** Python 3.10 or higher
- **Traffic Simulator:** [Eclipse SUMO](https://eclipse.dev/sumo/) installed with `SUMO_HOME` added to your system `PATH`
- **Frontend Server:** VS Code with the **Live Server** extension (or Python's built-in `http.server`)

---

## Project Structure

```text
CrowdSense-Urban/
├── backend/
│   ├── __init__.py
│   ├── main.py                # FastAPI server & REST endpoints
│   ├── map_processor.py       # OSMnx/NetworkX road graph & GeoJSON extractor
│   ├── trajectory_parser.py   # Streaming SUMO FCD XML trajectory parser
│   └── grid_utils.py          # Spatial grid partitioning & CPU GB-UMS optimizer
├── data/
│   ├── osm_maps/              # Raw OpenStreetMap (.osm) & SUMO network files
│   │   └── map.osm
│   └── sumo_logs/             # SUMO Floating Car Data (.xml) trajectory logs
│       └── traffic_log.xml
└── frontend/
    ├── index.html             # Dashboard UI & sidebar controls
    ├── style.css              # Dashboard layout & theme styles
    └── app.js                 # Leaflet map rendering, animation & API integration
```

---

## Setup & Installation

### 1. Clone the Repository
```powershell
git clone [https://github.com/](https://github.com/)Naitik152singh/CrowdSense---Urban-Node-Selection.git
cd CrowdSense-Urban
```

### 2. Create and Activate a Virtual Environment (Windows PowerShell)
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
> **Note:** If PowerShell blocks script execution, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once and re-activate.

### 3. Install Python Dependencies
```powershell
pip install --upgrade pip
pip install fastapi "uvicorn[standard]" python-multipart osmnx networkx geopandas pandas numpy pydantic
```

### 4. Prepare Map & SUMO Traffic Data
1. Generate a road network scenario using SUMO's `osmWebWizard.py` (or extract your region's `.osm` file from `osm_bbox.osm.xml.gz`) and place the `.osm` file inside `data/osm_maps/` (e.g., `data/osm_maps/map.osm`).
2. Generate WGS84 GPS vehicle trajectories using SUMO's `--fcd-output.geo` flag and save the output inside `data/sumo_logs/`:
```powershell
sumo -c osm.sumocfg --fcd-output data/sumo_logs/traffic_log.xml --fcd-output.geo --end 1800
```

---

## Running the Application

### 1. Start the FastAPI Backend
From the project root (`CrowdSense-Urban/`) with `venv` active:
```powershell
uvicorn backend.main:app --reload
```
- **API Base URL:** `http://127.0.0.1:8000`
- **Interactive API Docs (Swagger UI):** `http://127.0.0.1:8000/docs`

### 2. Launch the Frontend Dashboard
- **Option A (VS Code Live Server):** Right-click `frontend/index.html` in VS Code and select **Open with Live Server** (`http://127.0.0.1:5500`).
- **Option B (Python HTTP Server):** Open a second terminal in the project root and run:
```powershell
python -m http.server 5500 --directory frontend
```
Then open `http://127.0.0.1:5500` in your browser.

### 3. Run Spatiotemporal Node Selection
1. Click **Load City Map** and enter `map.osm` (or any `.osm` file inside `data/osm_maps/`).
2. Click **Load Traffic Sim** and enter `traffic_log.xml` (or any `.xml` file inside `data/sumo_logs/`).
3. Configure **Sensing Budget ($K$)** and **Spatial Grid ($N \times N$)** using the sidebar sliders.
4. Click **Run Node Selection (GB-UMS)** to select the top-$K$ sensing vehicles (highlighted in green) and inspect spatial/spatiotemporal coverage metrics in the sidebar.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/upload/map/` | Upload a custom `.osm` file to `data/osm_maps/` |
| `POST` | `/upload/trajectory/` | Upload a SUMO FCD `.xml` log to `data/sumo_logs/` |
| `GET` | `/network/{filename}` | Extract road network statistics and GeoJSON edges |
| `GET` | `/trajectory/{filename}` | Parse ordered `[lat, lon]` vehicle paths from SUMO FCD XML |
| `POST` | `/optimize/gb-ums` | Run CPU Greedy-Based Utility Maximization (GB-UMS) for budget $K$ |
