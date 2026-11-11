import numpy as np

def create_spatial_grid(min_lat, max_lat, min_lon, max_lon, grid_size=10):
    """
    Divides the map's bounding box into a uniform spatial grid.
    """
    # 1. Generate evenly spaced points for latitudes (Y-axis)
    lat_bins = np.linspace(min_lat, max_lat, grid_size + 1)
    
    # 2. Generate evenly spaced points for longitudes (X-axis)
    lon_bins = np.linspace(min_lon, max_lon, grid_size + 1)
    
    # 3. Initialize a list to hold the grid cell boundaries
    grid_cells = []
    
    # 4. Loop through the spatial bins to define each cell
    for i in range(grid_size):
        for j in range(grid_size):
            cell_bbox = {
                "id": f"cell_{i}_{j}",
                "min_lat": lat_bins[i],
                "max_lat": lat_bins[i+1],
                "min_lon": lon_bins[j],
                "max_lon": lon_bins[j+1]
            }
            grid_cells.append(cell_bbox)
            
    return {
        "grid_dimensions": f"{grid_size}x{grid_size}",
        "total_cells": len(grid_cells),
        "cells": grid_cells
    }