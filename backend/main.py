from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import os
import shutil
from backend.map_processor import extract_network_graph
from backend.trajectory_parser import parse_sumo_fcd
from backend.grid_utils import run_gb_ums

# 1. App Initialization
app = FastAPI(title="CrowdSense-Urban API")

# 2. CORS Middleware Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Directory Configuration
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIRS = {
    "osm": os.path.join(BASE_DIR, "data", "osm_maps"),
    "sumo": os.path.join(BASE_DIR, "data", "sumo_logs")
}

for dir_path in UPLOAD_DIRS.values():
    os.makedirs(dir_path, exist_ok=True)

# 4. Map Upload Endpoint
@app.post("/upload/map/")
async def upload_map(file: UploadFile = File(...)):
    if not file.filename.endswith('.osm'):
        raise HTTPException(status_code=400, detail="Invalid file type. Only .osm allowed.")
    
    file_path = os.path.join(UPLOAD_DIRS["osm"], file.filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    return {"filename": file.filename, "message": "Map uploaded successfully.", "path": file_path}

# 5. Trajectory Log Upload Endpoint
@app.post("/upload/trajectory/")
async def upload_trajectory(file: UploadFile = File(...)):
    if not file.filename.endswith('.xml'):
        raise HTTPException(status_code=400, detail="Invalid file type. Only .xml allowed.")
        
    file_path = os.path.join(UPLOAD_DIRS["sumo"], file.filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    return {"filename": file.filename, "message": "Trajectory log uploaded successfully.", "path": file_path}

@app.get("/network/{filename}")
async def get_network(filename: str):
    file_path = os.path.join(UPLOAD_DIRS["osm"], filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Map file not found.")
        
    try:
        # Process the map to generate the graph and GeoJSON
        processed_data = extract_network_graph(file_path)
        
        # Return only the frontend-friendly data (stats and GeoJSON)
        return {
            "stats": processed_data["stats"],
            "geojson": processed_data["geojson"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing map: {str(e)}")

@app.get("/trajectory/{filename}")
async def get_trajectory(filename: str):
    file_path = os.path.join(UPLOAD_DIRS["sumo"], filename)
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Trajectory log not found.")
        
    try:
        paths = parse_sumo_fcd(file_path)
        return {"trajectories": paths}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error parsing log: {str(e)}")

# 6. Spatiotemporal Node Selection (GB-UMS) Endpoint
class OptimizationRequest(BaseModel):
    osm_filename: str = Field(default="map.osm")
    trajectory_filename: str = Field(default="traffic_log.xml")
    budget_k: int = Field(default=10, ge=1, le=500)
    grid_size: int = Field(default=10, ge=2, le=100)
    time_bucket: int = Field(default=30, ge=1, le=3600)


@app.post("/optimize/gb-ums")
async def optimize_nodes(req: OptimizationRequest):
    osm_path = os.path.join(UPLOAD_DIRS["osm"], req.osm_filename)
    traj_path = os.path.join(UPLOAD_DIRS["sumo"], req.trajectory_filename)

    if not os.path.exists(osm_path):
        raise HTTPException(status_code=404, detail=f"Map file not found: {req.osm_filename}")
    if not os.path.exists(traj_path):
        raise HTTPException(status_code=404, detail=f"Trajectory log not found: {req.trajectory_filename}")

    try:
        paths = parse_sumo_fcd(traj_path)
        result = run_gb_ums(
            osm_path=osm_path,
            raw_trajectories=paths,
            budget_k=req.budget_k,
            grid_size=req.grid_size,
            time_bucket=req.time_bucket,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running GB-UMS optimization: {str(e)}")
