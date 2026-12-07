import osmnx as ox
import json
import traceback
import xml.etree.ElementTree as ET
import tempfile
import os


def _strip_clipped_nodes(file_path: str) -> str:
    """Removes dangling <nd ref='...'> references left when osmWebWizard clips roads at the map border."""
    tree = ET.parse(file_path)
    root = tree.getroot()

    valid_nodes = {node.get("id") for node in root.findall("node")}

    for way in list(root.findall("way")):
        for nd in list(way.findall("nd")):
            if nd.get("ref") not in valid_nodes:
                way.remove(nd)
        if len(way.findall("nd")) < 2:
            root.remove(way)

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".osm")
    tmp.close()
    tree.write(tmp.name, encoding="utf-8", xml_declaration=True)
    return tmp.name


def extract_network_graph(file_path: str):
    cleaned_path = None
    try:
        # 0. Remove missing boundary-clipped node refs so OSMnx add_edge_lengths() doesn't crash
        cleaned_path = _strip_clipped_nodes(file_path)

        # 1. Parse .osm file (retain_all=True prevents dropping roads in cropped extracts)
        G = ox.graph_from_xml(cleaned_path, simplify=True, retain_all=True)

        # 2. Extract basic topological statistics
        stats = {
            "nodes": len(G.nodes),
            "edges": len(G.edges),
            "intersections": len([n for n, d in G.degree() if d > 2])
        }

        # 3. Convert graph edges to GeoDataFrame and flatten the (u, v, key) MultiIndex
        _, gdf_edges = ox.graph_to_gdfs(G)
        gdf_edges = gdf_edges.reset_index()

        # 4. Sanitize list/tuple OSM tags (created by simplify=True) so .to_json() does not crash
        for col in gdf_edges.columns:
            if col != "geometry":
                gdf_edges[col] = gdf_edges[col].apply(
                    lambda x: str(x) if isinstance(x, (list, tuple, set, dict)) else x
                )

        edges_geojson = json.loads(gdf_edges.to_json())

        return {
            "networkx_graph": G,
            "stats": stats,
            "geojson": {
                "edges": edges_geojson
            }
        }
    except Exception:
        # Prints the exact failing line in your VS Code terminal
        traceback.print_exc()
        raise
    finally:
        if cleaned_path and os.path.exists(cleaned_path):
            os.remove(cleaned_path)
