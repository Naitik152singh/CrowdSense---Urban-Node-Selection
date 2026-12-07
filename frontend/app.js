// 1. Initialize the Leaflet Map
const map = L.map('map').setView([50.9375, 6.9603], 13);

// 2. Add the base tile layer (The visual background map)
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19
}).addTo(map);

// 3. Define the Backend URL and active file state
const API_BASE_URL = "http://localhost:8000";
let currentOsmFilename = "map.osm";
let currentTrajectoryFilename = "traffic_log.xml";

// 4. Function to fetch and draw the OSM Network
async function loadCityMap() {
    const filename = prompt("Enter the name of the uploaded map file (e.g., city.osm):", currentOsmFilename);
    if (!filename) return;

    currentOsmFilename = filename.trim();

    try {
        const response = await fetch(`${API_BASE_URL}/network/${currentOsmFilename}`);
        const data = await response.json();

        // 5. Draw the road edges on the map using Leaflet's GeoJSON parser
        if (data.geojson && data.geojson.edges) {
            const roadLayer = L.geoJSON(data.geojson.edges, {
                style: function () {
                    return {
                        color: "#2c3e50",
                        weight: 2,
                        opacity: 0.6
                    };
                }
            }).addTo(map);

            map.fitBounds(roadLayer.getBounds());
            console.log("Map drawn successfully!", data.stats);
        }
    } catch (error) {
        console.error("Error loading the map:", error);
        alert("Failed to load map. Make sure the FastAPI server is running.");
    }
}

// 6. Attach the function to the sidebar button
document.getElementById("loadMapBtn").addEventListener("click", loadCityMap);

let vehicleAnimationTimer = null;
let allTrajectories = [];
const gridLayerGroup = L.layerGroup().addTo(map);
const trafficLayerGroup = L.layerGroup().addTo(map);

let selectedVehicleIds = new Set();
let latestGridCells = [];
let latestOptMetrics = null;

// 7. Fetch SUMO trajectories once and store them in memory
async function loadTrafficSim() {
    const filename = prompt("Enter the name of the uploaded SUMO log (e.g., traffic_log.xml):", currentTrajectoryFilename);
    if (!filename) return;

    currentTrajectoryFilename = filename.trim();
    selectedVehicleIds.clear();
    latestGridCells = [];
    latestOptMetrics = null;
    gridLayerGroup.clearLayers();

    try {
        const response = await fetch(`${API_BASE_URL}/trajectory/${currentTrajectoryFilename}`);
        if (!response.ok) {
            const err = await response.json();
            alert(`Backend Error (${response.status}): ${err.detail}`);
            return;
        }

        const data = await response.json();
        if (data.trajectories) {
            allTrajectories = data.trajectories;

            const budgetSlider = document.getElementById("budgetSlider");
            if (allTrajectories.length > 0) {
                budgetSlider.max = Math.max(50, allTrajectories.length);
            }

            renderTrafficSimulation();
        }
    } catch (error) {
        console.error("Error loading the traffic simulation:", error);
        alert("Failed to load traffic data. Make sure your FastAPI server is running.");
    }
}

// 8. Render N x N spatial grid rectangles (green = covered, red tint = uncovered road cell)
function renderSpatialGrid() {
    gridLayerGroup.clearLayers();

    const showGrid = document.getElementById("showGridCheckbox").checked;
    if (!showGrid || latestGridCells.length === 0) return;

    latestGridCells.forEach(cell => {
        let fillColor = "#7f8c8d";
        let borderColor = "#7f8c8d";
        let fillOpacity = 0.03;
        let statusLabel = "No Road Traffic";

        if (cell.is_covered) {
            fillColor = "#2ecc71";
            borderColor = "#27ae60";
            fillOpacity = 0.30;
            statusLabel = "Covered by Selected Nodes";
        } else if (cell.has_road_traffic) {
            fillColor = "#e74c3c";
            borderColor = "#c0392b";
            fillOpacity = 0.14;
            statusLabel = "Uncovered Blind Spot";
        }

        const rect = L.rectangle(cell.bounds, {
            color: borderColor,
            weight: 1,
            fillColor: fillColor,
            fillOpacity: fillOpacity
        }).addTo(gridLayerGroup);

        rect.bindPopup(`<b>Cell:</b> ${cell.id}<br><b>Status:</b> ${statusLabel}`);
    });
}

// 9. Render and animate vehicles based on Density, Delay, Trails, and Selected Sensing Nodes
function renderTrafficSimulation() {
    const densityPercent = parseInt(document.getElementById("densitySlider").value, 10);
    const delayMs = parseInt(document.getElementById("delaySlider").value, 10);
    const budgetK = parseInt(document.getElementById("budgetSlider").value, 10);
    const gridSize = parseInt(document.getElementById("gridSizeSlider").value, 10);
    const showTrails = document.getElementById("showTrailsCheckbox").checked;

    // Update numeric labels next to all sliders
    document.getElementById("densityValue").textContent = `${densityPercent}%`;
    document.getElementById("delayValue").textContent = `${delayMs} ms`;
    document.getElementById("budgetValue").textContent = `${budgetK}`;
    document.getElementById("gridSizeValue").textContent = `${gridSize}×${gridSize}`;

    if (allTrajectories.length === 0) return;

    // Stop previous animation timer and wipe old markers/lines from the map
    if (vehicleAnimationTimer) clearInterval(vehicleAnimationTimer);
    trafficLayerGroup.clearLayers();

    // Slice by density, while always retaining selected green sensing vehicles
    const activeCount = Math.max(1, Math.floor((densityPercent / 100) * allTrajectories.length));
    const slicedVehicles = allTrajectories.slice(0, activeCount);
    const slicedIds = new Set(slicedVehicles.map(v => String(v.vehicle_id)));

    const forcedSelectedVehicles = allTrajectories.filter(
        v => selectedVehicleIds.has(String(v.vehicle_id)) && !slicedIds.has(String(v.vehicle_id))
    );
    const activeVehicles = [...slicedVehicles, ...forcedSelectedVehicles];
    const animatedVehicles = [];

    activeVehicles.forEach(vehicle => {
        if (!vehicle.path || vehicle.path.length === 0) return;

        const vehIdStr = String(vehicle.vehicle_id);
        const isSelected = selectedVehicleIds.has(vehIdStr);

        // Draw route trails if checked (green for selected sensors, red for unselected)
        if (showTrails) {
            L.polyline(vehicle.path, {
                color: isSelected ? '#2ecc71' : '#e74c3c',
                weight: isSelected ? 3 : 2,
                opacity: isSelected ? 0.75 : 0.35,
                dashArray: isSelected ? null : '5, 8'
            }).addTo(trafficLayerGroup);
        }

        // Color selected sensing vehicles green (#2ecc71) and unselected blue (#2980b9)
        const marker = L.circleMarker(vehicle.path[0], {
            radius: isSelected ? 7 : 5,
            color: isSelected ? '#145a32' : '#ffffff',
            weight: isSelected ? 2 : 1.5,
            fillColor: isSelected ? '#2ecc71' : '#2980b9',
            fillOpacity: 1
        }).addTo(trafficLayerGroup);

        if (isSelected) {
            marker.bringToFront();
        }

        const roleTag = isSelected
            ? `<span style="color:#27ae60;font-weight:bold;">Selected Sensing Node</span>`
            : `Unselected Vehicle`;
        marker.bindPopup(`<b>Vehicle ID:</b> ${vehIdStr}<br>${roleTag}`);

        animatedVehicles.push({
            marker: marker,
            path: vehicle.path,
            step: 0
        });
    });

    // Build sidebar stats HTML (simulation stats + optional GB-UMS coverage metrics)
    let statsHtml = `
        <strong>Simulation Active</strong><br>
        Vehicles Shown: <b>${activeVehicles.length}</b> / ${allTrajectories.length}<br>
        Step Delay: <b>${delayMs} ms</b>
    `;

    if (latestOptMetrics) {
        statsHtml += `
            <div class="coverage-badge">
                <strong>GB-UMS Node Selection</strong><br>
                Grid Coverage: <span class="coverage-score">${latestOptMetrics.spatiotemporal_coverage_pct}%</span><br>
                Spatial Cells: <b>${latestOptMetrics.covered_spatial_cells}</b> / ${latestOptMetrics.total_active_spatial_cells} (${latestOptMetrics.spatial_coverage_pct}%)<br>
                Selected Nodes: <b>${latestOptMetrics.selected_count}</b> / ${latestOptMetrics.budget_k}<br>
                CPU Runtime: <b>${latestOptMetrics.execution_time_ms} ms</b>
            </div>
        `;
    }

    document.getElementById("stats-panel").innerHTML = statsHtml;

    // Start the movement loop at the selected millisecond delay
    vehicleAnimationTimer = setInterval(() => {
        animatedVehicles.forEach(v => {
            v.step = (v.step + 1) % v.path.length;
            v.marker.setLatLng(v.path[v.step]);
        });
    }, delayMs);
}

// 10. Call CPU GB-UMS endpoint and highlight selected vehicles + covered cells
async function runNodeSelection() {
    const budgetK = parseInt(document.getElementById("budgetSlider").value, 10);
    const gridSize = parseInt(document.getElementById("gridSizeSlider").value, 10);
    const runBtn = document.getElementById("runOptBtn");

    runBtn.disabled = true;
    runBtn.textContent = "Optimizing...";

    try {
        const response = await fetch(`${API_BASE_URL}/optimize/gb-ums`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                osm_filename: currentOsmFilename,
                trajectory_filename: currentTrajectoryFilename,
                budget_k: budgetK,
                grid_size: gridSize,
                time_bucket: 30
            })
        });

        const data = await response.json();
        if (!response.ok) {
            alert(`Optimization Error (${response.status}): ${data.detail}`);
            return;
        }

        selectedVehicleIds = new Set(data.selected_vehicle_ids.map(String));
        latestGridCells = data.cells || [];
        latestOptMetrics = data.metrics || null;

        renderSpatialGrid();
        renderTrafficSimulation();
    } catch (error) {
        console.error("Error running GB-UMS optimization:", error);
        alert("Failed to run node selection. Ensure FastAPI is running and map/traffic files exist.");
    } finally {
        runBtn.disabled = false;
        runBtn.textContent = "Run Node Selection (GB-UMS)";
    }
}

// 11. Attach button and live slider listeners
document.getElementById("loadTrafficBtn").addEventListener("click", loadTrafficSim);
document.getElementById("runOptBtn").addEventListener("click", runNodeSelection);
document.getElementById("densitySlider").addEventListener("input", renderTrafficSimulation);
document.getElementById("delaySlider").addEventListener("input", renderTrafficSimulation);
document.getElementById("budgetSlider").addEventListener("input", renderTrafficSimulation);
document.getElementById("gridSizeSlider").addEventListener("input", renderTrafficSimulation);
document.getElementById("showTrailsCheckbox").addEventListener("change", renderTrafficSimulation);
document.getElementById("showGridCheckbox").addEventListener("change", renderSpatialGrid);