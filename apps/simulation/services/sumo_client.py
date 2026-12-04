"""
TraCI Client Wrapper for SUMO Simulation.
Provides a clean interface for Django/Celery to interact with the running simulation.
"""
import os
import sys
import logging

# Ensure SUMO_HOME is set, or try to find it
if "SUMO_HOME" in os.environ:
    tools = os.path.join(os.environ["SUMO_HOME"], "tools")
    if tools not in sys.path:
        sys.path.append(tools)
else:
    # Fallback to standard Windows installation path if not in env
    fallback_path = r"C:\Program Files (x86)\Eclipse\Sumo\tools"
    if os.path.exists(fallback_path) and fallback_path not in sys.path:
        sys.path.append(fallback_path)
    else:
        logging.warning(
            "SUMO_HOME environment variable is not set. TraCI imports may fail.")

import traci

logger = logging.getLogger(__name__)


class SumoClient:
    """Wrapper around TraCI to control the SUMO simulation and extract data."""

    def __init__(self, use_gui=False):
        self.use_gui = use_gui
        self.is_running = False

    def start(self, sumocfg_path):
        """Starts the SUMO simulation."""
        if self.is_running:
            logger.warning("Simulation is already running.")
            return

        if not os.path.exists(sumocfg_path):
            raise FileNotFoundError(
                f"SUMO config file not found: {sumocfg_path}")

        binary_name = "sumo-gui" if self.use_gui else "sumo"
        # Try to construct full path if possible
        if "SUMO_HOME" in os.environ:
            binary = os.path.join(
                os.environ["SUMO_HOME"], "bin", f"{binary_name}.exe")
        else:
            fallback_bin = rf"C:\Program Files (x86)\Eclipse\Sumo\bin\{binary_name}.exe"
            if os.path.exists(fallback_bin):
                binary = fallback_bin
            else:
                binary = binary_name  # Rely on PATH

        # Build command
        cmd = [binary, "-c", sumocfg_path, "--step-length", "1.0"]

        try:
            logger.info(f"Starting SUMO with command: {' '.join(cmd)}")
            traci.start(cmd)
            self.is_running = True
        except Exception as e:
            logger.error(f"Failed to start SUMO: {e}")
            raise

    def step(self):
        """Advances the simulation by one step."""
        if not self.is_running:
            raise RuntimeError("Cannot step; simulation is not running.")
        traci.simulationStep()

    def get_time(self):
        """Returns current simulation time in seconds."""
        if not self.is_running:
            return 0
        return traci.simulation.getTime()

    def get_vehicle_data(self):
        """Extracts positions and speeds of all vehicles."""
        if not self.is_running:
            return []

        vehicles = []
        for veh_id in traci.vehicle.getIDList():
            x, y = traci.vehicle.getPosition(veh_id)
            speed = traci.vehicle.getSpeed(veh_id)
            edge_id = traci.vehicle.getRoadID(veh_id)
            vtype = traci.vehicle.getTypeID(veh_id)

            # Convert SUMO network coordinates to Geo coordinates (Lat/Lng)
            lon, lat = traci.simulation.convertGeo(x, y)

            vehicles.append({
                "id": veh_id,
                "lat": lat,
                "lng": lon,
                "speed": speed,
                "edge_id": edge_id,
                "type": vtype,
            })

        return vehicles

    def get_traffic_signals(self):
        """Extracts current phases of traffic signals."""
        if not self.is_running:
            return []

        signals = []
        for tls_id in traci.trafficlight.getIDList():
            state = traci.trafficlight.getRedYellowGreenState(tls_id)
            lat, lon = 0.0, 0.0
            
            try:
                # Typically TLS ID matches the junction ID it controls
                x, y = traci.junction.getPosition(tls_id)
                lon, lat = traci.simulation.convertGeo(x, y)
            except Exception:
                pass # fallback to 0.0 if not found

            signals.append({
                "id": tls_id,
                "state": state,  # String like "rrGGggrr"
                "lat": lat,
                "lng": lon,
                "is_corridor": False  # Will be updated by GenAI/BDI engine
            })

        return signals

    def get_vehicle_route_coords(self, veh_id):
        """Extracts the full route geometry as a list of [lat, lng] coordinates."""
        if not self.is_running:
            return []
        try:
            edges = traci.vehicle.getRoute(veh_id)
            coords = []
            for edge in edges:
                # Use the first lane of the edge to get the shape
                lane_id = f"{edge}_0"
                try:
                    shape = traci.lane.getShape(lane_id)
                    for x, y in shape:
                        lon, lat = traci.simulation.convertGeo(x, y)
                        coords.append([lat, lon])
                except traci.exceptions.TraCIException:
                    pass
            return coords
        except traci.exceptions.TraCIException:
            return []

    def spawn_vehicle(self, veh_id, start_edge, end_edge, vtype="DEFAULT_VEHTYPE"):
        """Calculates a route and spawns a vehicle in the simulation."""
        if not self.is_running:
            return False
        try:
            route = traci.simulation.findRoute(start_edge, end_edge)
            if not route.edges:
                logger.warning(
                    f"No route found from {start_edge} to {end_edge}")
                return False

            route_id = f"route_{veh_id}"
            # Only add the route if it doesn't already exist
            if route_id not in traci.route.getIDList():
                traci.route.add(route_id, route.edges)

            traci.vehicle.add(veh_id, route_id, typeID=vtype)
            traci.vehicle.setColor(veh_id, (255, 0, 0, 255))  # Red
            logger.info(f"Spawned {veh_id} on route {route_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to spawn vehicle {veh_id}: {e}")
            return False

    def stop(self):
        """Stops the simulation and closes TraCI connection."""
        if self.is_running:
            try:
                traci.close()
            except traci.exceptions.FatalTraCIError:
                pass  # Connection already closed
            self.is_running = False
            logger.info("SUMO simulation stopped.")
            
    def set_traffic_light_phase(self, tls_id, phase_index):
        """Overrides the current phase of a traffic light."""
        if not self.is_running:
            return
        try:
            traci.trafficlight.setPhase(tls_id, phase_index)
        except Exception as e:
            logger.error(f"Error setting phase for {tls_id}: {e}")

    def set_traffic_light_program(self, tls_id, program_id):
        """Changes the program (logic) of a traffic light."""
        if not self.is_running:
            return
        try:
            traci.trafficlight.setProgram(tls_id, program_id)
        except Exception as e:
            logger.error(f"Error setting program for {tls_id}: {e}")

    def get_edge_graph(self, sumocfg_path):
        """Builds a NetworkX DiGraph where nodes are SUMO edge IDs and edges are connections."""
        import xml.etree.ElementTree as ET
        import networkx as nx
        import sumolib
        tree = ET.parse(sumocfg_path)
        net_file = tree.getroot().find('input/net-file').get('value')
        net_path = os.path.join(os.path.dirname(sumocfg_path), net_file)
        
        net = sumolib.net.readNet(net_path)
        G = nx.DiGraph()
        for edge in net.getEdges():
            eid = edge.getID()
            length = edge.getLength()
            speed = edge.getSpeed()
            travel_time = length / speed if speed > 0 else 10
            G.add_node(eid, length=length, travel_time=travel_time)
            
            for to_edge in edge.getOutgoing():
                to_eid = to_edge.getID()
                G.add_edge(eid, to_eid, length=length, travel_time=travel_time)
        return G
