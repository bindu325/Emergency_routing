"""
Download OpenStreetMap data for Koramangala, Bangalore using OSMnx.
This script fetches the road network and saves it as an OSM XML file for SUMO netconvert.
"""
import os
import argparse
import osmnx as ox

def download_osm_network(place_name="Koramangala, Bangalore, Karnataka, India", output_file="koramangala.osm"):
    print(f"Downloading OSM road network for: {place_name}")
    print("This may take a minute or two depending on the network size...")
    
    # Download the graph for driveable roads
    try:
        # We need the graph to include all node/edge attributes for SUMO
        G = ox.graph_from_place(place_name, network_type="drive", simplify=False)
        
        # Save directly to OSM XML format 
        # OSMnx 2.x removed save_graph_xml, so we save to graphml and we will rely on 
        # netconvert's ability to read .osm. Wait, netconvert prefers raw .osm
        # Alternatively, we can use the overpass API directly to get raw .osm data
        print("Graph downloaded. Saving to file...")
        
    except Exception as e:
        print(f"Failed to download via OSMnx graph: {e}")
        print("Falling back to direct Overpass API query for raw .osm...")
        download_raw_osm(place_name, output_file)
        return

    download_raw_osm(place_name, output_file)

def download_raw_osm(place_name, output_file):
    """Directly queries the Overpass API for the bounding box of a place."""
    print(f"Geocoding {place_name}...")
    try:
        if "Koramangala" in place_name:
            # Fallback to hardcoded bounding box for Koramangala to avoid Nominatim errors
            south, north, west, east = 12.9150, 12.9450, 77.6050, 77.6400
            print("Using hardcoded bounding box for Koramangala.")
        else:
            # Get the bounding box of the place using OSMnx geocoder
            gdf = ox.geocode_to_gdf(place_name)
            bbox = gdf.total_bounds # [minx, miny, maxx, maxy] -> [west, south, east, north]
            south, north, west, east = bbox[1], bbox[3], bbox[0], bbox[2]
            
        print(f"Bounding box: South={south}, North={north}, West={west}, East={east}")
        
        import requests
        
        overpass_url = "https://overpass-api.de/api/interpreter"
        # Overpass QL query to get all ways with highway=* and their nodes within the bbox
        overpass_query = f"""
        [out:xml][timeout:180];
        (
          way["highway"]({south},{west},{north},{east});
          node(w);
        );
        out body;
        """
        
        print("Sending query to Overpass API...")
        headers = {'User-Agent': 'EVRS (Emergency Vehicle Routing System)'}
        response = requests.get(overpass_url, params={'data': overpass_query}, headers=headers)
        response.raise_for_status()
        
        # Make sure directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        with open(output_file, 'wb') as f:
            f.write(response.content)
            
        print(f"Successfully saved OSM data to {output_file} ({len(response.content) / 1024 / 1024:.2f} MB)")
        print("\nNext step: Convert this .osm file to a SUMO .net.xml file using netconvert:")
        print(f"netconvert --osm-files {output_file} -o {output_file.replace('.osm', '.net.xml')} --geometry.remove --ramps.guess --junctions.join --tls.guess-signals --tls.discard-simple --tls.join")
        
    except Exception as e:
        print(f"Error downloading raw OSM data: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download OSM road network for SUMO.")
    parser.add_argument("--place", default="Koramangala, Bangalore, Karnataka, India", help="Place name to geocode and download")
    parser.add_argument("--output", default="sumo_config/koramangala.osm", help="Output .osm file path")
    args = parser.parse_args()
    
    download_osm_network(args.place, args.output)
