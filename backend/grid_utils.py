import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple
import numpy as np


def create_spatial_grid(
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float,
    grid_size: int = 10,
) -> Dict[str, Any]:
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
            south, north = float(lat_bins[i]), float(lat_bins[i + 1])
            west, east = float(lon_bins[j]), float(lon_bins[j + 1])

            cell_bbox = {
                "id": f"cell_{i}_{j}",
                "row": i,
                "col": j,
                "min_lat": south,
                "max_lat": north,
                "min_lon": west,
                "max_lon": east,
                "bounds": [[south, west], [north, east]],
                "has_road_traffic": False,
                "is_covered": False,
            }
            grid_cells.append(cell_bbox)

    return {
        "grid_dimensions": f"{grid_size}x{grid_size}",
        "total_cells": len(grid_cells),
        "lat_bins": lat_bins,
        "lon_bins": lon_bins,
        "cells": grid_cells,
    }


def extract_osm_bounds(osm_path: str | Path) -> Tuple[float, float, float, float]:
    """
    Extracts (min_lat, max_lat, min_lon, max_lon) from an .osm XML file.
    """
    min_lat, max_lat = float("inf"), float("-inf")
    min_lon, max_lon = float("inf"), float("-inf")
    found_nodes = False

    for _, elem in ET.iterparse(str(osm_path), events=("start",)):
        if elem.tag == "bounds":
            return (
                float(elem.attrib["minlat"]),
                float(elem.attrib["maxlat"]),
                float(elem.attrib["minlon"]),
                float(elem.attrib["maxlon"]),
            )
        elif elem.tag == "node":
            lat = float(elem.attrib["lat"])
            lon = float(elem.attrib["lon"])
            min_lat = min(min_lat, lat)
            max_lat = max(max_lat, lat)
            min_lon = min(min_lon, lon)
            max_lon = max(max_lon, lon)
            found_nodes = True
            elem.clear()

    if not found_nodes:
        raise ValueError(f"No <bounds> or <node> coordinates found in {osm_path}")

    return min_lat, max_lat, min_lon, max_lon


def _normalize_trajectories(raw_data: Any) -> Dict[str, List[Tuple[float, float, int]]]:
    """
    Normalizes parsed trajectory data into {vehicle_id: [(lat, lon, step_idx), ...]}.
    Handles both [{"vehicle_id": ..., "path": [...]}, ...] lists and {veh_id: [...]} dicts.
    """
    tracks: Dict[str, Any] = {}

    if isinstance(raw_data, list):
        for idx, item in enumerate(raw_data):
            if isinstance(item, dict) and "path" in item:
                veh_id = str(item.get("vehicle_id", idx))
                tracks[veh_id] = item["path"]
    elif isinstance(raw_data, dict):
        if "trajectories" in raw_data:
            return _normalize_trajectories(raw_data["trajectories"])
        tracks = raw_data
    else:
        raise ValueError("Unsupported trajectory data structure.")

    normalized: Dict[str, List[Tuple[float, float, int]]] = {}
    for veh_id, points in tracks.items():
        if not isinstance(points, list):
            continue
        parsed: List[Tuple[float, float, int]] = []
        for idx, pt in enumerate(points):
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                step = int(pt[2]) if len(pt) >= 3 else idx
                parsed.append((float(pt[0]), float(pt[1]), step))
            elif isinstance(pt, dict) and "lat" in pt and "lon" in pt:
                step = int(pt.get("time", pt.get("step", idx)))
                parsed.append((float(pt["lat"]), float(pt["lon"]), step))
        if parsed:
            normalized[str(veh_id)] = parsed

    return normalized


def map_trajectories_to_grid(
    trajectories: Dict[str, List[Tuple[float, float, int]]],
    lat_bins: np.ndarray,
    lon_bins: np.ndarray,
    time_bucket: int = 30,
) -> Dict[str, Set[Tuple[int, int, int]]]:
    """
    Maps each vehicle's GPS trace onto (row, col, time_epoch) spatiotemporal cells
    using the exact lat_bins and lon_bins created by create_spatial_grid().
    """
    grid_size = len(lat_bins) - 1
    min_lat, max_lat = float(lat_bins[0]), float(lat_bins[-1])
    min_lon, max_lon = float(lon_bins[0]), float(lon_bins[-1])
    bucket_size = max(1, int(time_bucket))

    vehicle_st_coverage: Dict[str, Set[Tuple[int, int, int]]] = {}

    for veh_id, points in trajectories.items():
        st_cells: Set[Tuple[int, int, int]] = set()
        for lat, lon, step in points:
            if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
                continue

            i = int(np.clip(np.searchsorted(lat_bins, lat, side="right") - 1, 0, grid_size - 1))
            j = int(np.clip(np.searchsorted(lon_bins, lon, side="right") - 1, 0, grid_size - 1))
            epoch = step // bucket_size

            st_cells.add((i, j, epoch))

        vehicle_st_coverage[veh_id] = st_cells

    return vehicle_st_coverage


def run_gb_ums(
    osm_path: str | Path,
    raw_trajectories: Any,
    budget_k: int = 10,
    grid_size: int = 10,
    time_bucket: int = 30,
) -> Dict[str, Any]:
    """
    Executes CPU Greedy-Based Utility Maximization (GB-UMS) on top of create_spatial_grid().
    """
    start_time = time.perf_counter()

    min_lat, max_lat, min_lon, max_lon = extract_osm_bounds(osm_path)
    grid_data = create_spatial_grid(min_lat, max_lat, min_lon, max_lon, grid_size=grid_size)
    trajectories = _normalize_trajectories(raw_trajectories)

    vehicle_st_coverage = map_trajectories_to_grid(
        trajectories=trajectories,
        lat_bins=grid_data["lat_bins"],
        lon_bins=grid_data["lon_bins"],
        time_bucket=time_bucket,
    )

    # Collect all reachable spatiotemporal and spatial cells across the entire fleet
    universe_st_cells: Set[Tuple[int, int, int]] = set()
    universe_spatial_cells: Set[Tuple[int, int]] = set()
    for st_set in vehicle_st_coverage.values():
        universe_st_cells.update(st_set)
        for i, j, _ in st_set:
            universe_spatial_cells.add((i, j))

    # Greedy submodular selection loop
    covered_st_cells: Set[Tuple[int, int, int]] = set()
    remaining_vehicles: Set[str] = set(vehicle_st_coverage.keys())
    selected_vehicles: List[Dict[str, Any]] = []

    effective_k = min(max(0, budget_k), len(remaining_vehicles))
    for rank in range(1, effective_k + 1):
        best_veh = None
        best_gain = 0

        for veh_id in remaining_vehicles:
            gain = len(vehicle_st_coverage[veh_id] - covered_st_cells)
            if gain > best_gain:
                best_gain = gain
                best_veh = veh_id

        if best_veh is None or best_gain == 0:
            break

        covered_st_cells.update(vehicle_st_coverage[best_veh])
        remaining_vehicles.remove(best_veh)
        selected_vehicles.append({
            "rank": rank,
            "vehicle_id": best_veh,
            "marginal_gain": best_gain,
            "vehicle_total_cells": len(vehicle_st_coverage[best_veh]),
        })

    # Mark covered and road-active cells inside the grid_cells list
    covered_spatial_cells = {(i, j) for (i, j, _) in covered_st_cells}
    for cell in grid_data["cells"]:
        coord = (cell["row"], cell["col"])
        cell["has_road_traffic"] = coord in universe_spatial_cells
        cell["is_covered"] = coord in covered_spatial_cells

    total_st = len(universe_st_cells)
    total_active_spatial = len(universe_spatial_cells)
    st_coverage_pct = round((len(covered_st_cells) / total_st) * 100, 2) if total_st > 0 else 0.0
    spatial_coverage_pct = (
        round((len(covered_spatial_cells) / total_active_spatial) * 100, 2)
        if total_active_spatial > 0
        else 0.0
    )
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 3)

    return {
        "algorithm": "CPU-GB-UMS",
        "grid_dimensions": grid_data["grid_dimensions"],
        "total_cells": grid_data["total_cells"],
        "metrics": {
            "budget_k": budget_k,
            "selected_count": len(selected_vehicles),
            "total_vehicles": len(vehicle_st_coverage),
            "covered_spatiotemporal_cells": len(covered_st_cells),
            "total_active_spatiotemporal_cells": total_st,
            "spatiotemporal_coverage_pct": st_coverage_pct,
            "covered_spatial_cells": len(covered_spatial_cells),
            "total_active_spatial_cells": total_active_spatial,
            "spatial_coverage_pct": spatial_coverage_pct,
            "execution_time_ms": elapsed_ms,
        },
        "selected_vehicles": selected_vehicles,
        "selected_vehicle_ids": [item["vehicle_id"] for item in selected_vehicles],
        "cells": grid_data["cells"],
    }
