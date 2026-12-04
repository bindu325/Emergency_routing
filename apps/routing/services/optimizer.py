"""
Multi-criteria Route Optimizer.
Calculates the best route factoring in distance, time, and active congestion.
"""
import networkx as nx
import logging

logger = logging.getLogger(__name__)

class RouteOptimizer:
    def __init__(self, road_network_graph):
        """
        Expects an OSMnx / NetworkX MultiDiGraph of the road network.
        """
        self.G = road_network_graph

    def update_edge_weights(self, congestion_data):
        """
        Dynamically updates the edge weights (travel time) based on live traffic data.
        """
        for edge_id, congestion_level in congestion_data.items():
            # Example: edge_id is a tuple (u, v, key)
            if self.G.has_edge(*edge_id):
                base_time = self.G.edges[edge_id].get("travel_time", 10)
                # Penalize congested edges
                penalty = 1.0 + (congestion_level * 0.5) 
                self.G.edges[edge_id]["current_weight"] = base_time * penalty

    def find_optimal_route(self, source_node, target_node, use_rl=True):
        """
        Uses Dijkstra's algorithm or RL to find the shortest path based on dynamically 
        updated weights.
        """
        try:
            # Default to 'length' if current_weight isn't set
            weight = "current_weight"
            
            if not use_rl:
                return nx.shortest_path(self.G, source_node, target_node, weight=weight)
                
            # Phase 10: RL Integration
            k = 3
            from itertools import islice
            try:
                # Get up to k shortest paths
                paths_gen = nx.shortest_simple_paths(self.G, source_node, target_node, weight=weight)
                candidates = list(islice(paths_gen, k))
            except nx.NetworkXNoPath:
                logger.error(f"No route found between {source_node} and {target_node}")
                return None
                
            if len(candidates) <= 1:
                return candidates[0] if candidates else None
                
            features = []
            for path in candidates:
                time_val = 0
                dist_val = 0
                # Assuming simple DiGraph/MultiDiGraph
                for i in range(len(path)-1):
                    edge_data = self.G.get_edge_data(path[i], path[i+1])
                    # Handle MultiDiGraph edge structure
                    if isinstance(edge_data, dict) and 0 in edge_data:
                        edge_data = edge_data[0]
                    time_val += edge_data.get(weight, edge_data.get("length", 10))
                    dist_val += edge_data.get("length", 10)
                
                features.append({
                    "time": time_val,
                    "distance": dist_val,
                    "congestion": 0, 
                    "hazards": 0
                })
                
            from apps.intelligence.services.rl_trainer import RLTrainer
            trainer = RLTrainer()
            best_idx = trainer.predict_best_route(features)
            
            # Ensure valid index
            if best_idx >= len(candidates):
                best_idx = 0
                
            logger.info(f"RL selected route index {best_idx} from {len(candidates)} candidates.")
            return candidates[best_idx]
            
        except nx.NetworkXNoPath:
            logger.error(f"No route found between {source_node} and {target_node}")
            return None
        except Exception as e:
            logger.error(f"Routing error: {e}")
            return None
