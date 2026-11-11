import osmnx as ox
import networkx as nx
import json

def extract_network_graph(file_path: str):
    """
    Parses an .osm file and returns a NetworkX graph and a GeoJSON representation.
    """
    # 1. Load the raw OSM data into a multidigraph
    G = ox.graph_from_xml(file_path, simplify=True)
    
    # 2. Project the graph to calculate accurate spatial distances
    G_projected = ox.project_graph(G)
    
    # 3. Extract basic topological statistics
    stats = {
        "nodes": len(G.nodes),
        "edges": len(G.edges),
        "intersections": len([n for n, d in G.degree() if d > 2])
    }
    
    # 4. Convert the graph into GeoPandas DataFrames
    gdf_nodes, gdf_edges = ox.graph_to_gdfs(G)
    
    # 5. Convert DataFrames to GeoJSON format for the frontend
    # We drop columns with complex objects that cannot be easily serialized to JSON
    if 'geometry' in gdf_nodes:
        nodes_geojson = json.loads(gdf_nodes.reset_index().to_json())
    else:
        nodes_geojson = {}
        
    if 'geometry' in gdf_edges:
        # Drop list-based columns like 'osmid' which might contain multiple IDs
        cols_to_drop = [col for col in gdf_edges.columns if gdf_edges[col].apply(type).eq(list).any()]
        gdf_edges_clean = gdf_edges.drop(columns=cols_to_drop)
        edges_geojson = json.loads(gdf_edges_clean.reset_index().to_json())
    else:
        edges_geojson = {}

    return {
        "networkx_graph": G,
        "stats": stats,
        "geojson": {
            "nodes": nodes_geojson,
            "edges": edges_geojson
        }
    }