import xml.etree.ElementTree as ET
import pandas as pd

def parse_sumo_fcd(file_path: str):
    """
    Parses a SUMO Floating Car Data (FCD) XML file to extract vehicle trajectories.
    """
    # 1. Parse the XML tree
    tree = ET.parse(file_path)
    root = tree.getroot()
    
    trajectory_data = []
    
    # 2. Iterate through each timestep in the simulation
    for timestep in root.findall('timestep'):
        time = float(timestep.get('time'))
        
        # 3. Extract data for every vehicle present at this exact second
        for vehicle in timestep.findall('vehicle'):
            veh_id = vehicle.get('id')
            # Extract lat/lon. If the simulation doesn't use geo-coordinates, fallback to raw x/y
            lat = float(vehicle.get('lat', vehicle.get('y', 0)))
            lon = float(vehicle.get('lon', vehicle.get('x', 0)))
            speed = float(vehicle.get('speed', 0))
            
            trajectory_data.append({
                "time": time,
                "vehicle_id": veh_id,
                "lat": lat,
                "lon": lon,
                "speed": speed
            })
            
    # 4. Convert to a Pandas DataFrame for high-performance grouping
    df = pd.DataFrame(trajectory_data)
    
    # 5. Group the data by vehicle ID to create continuous path lines
    grouped = df.groupby('vehicle_id')
    
    # 6. Format as JSON-ready structures for the frontend Leaflet map
    vehicle_paths = []
    for veh_id, group in grouped:
        # Sort by time to ensure the drawn path goes from start to finish
        sorted_group = group.sort_values(by='time')
        # Create a list of [lat, lon] pairs for this specific vehicle
        coordinates = list(zip(sorted_group['lat'], sorted_group['lon']))
        
        vehicle_paths.append({
            "vehicle_id": veh_id,
            "path": coordinates
        })
        
    return vehicle_paths