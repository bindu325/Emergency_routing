"""
Gymnasium environment for Reinforcement Learning based Traffic Signal Control.
"""
import gymnasium as gym
from gymnasium import spaces
import numpy as np
import traci
import logging

logger = logging.getLogger(__name__)

class SumoTrafficEnv(gym.Env):
    """
    Custom Environment that follows gym interface.
    The RL agent learns to control a traffic light to minimize delay, 
    with a massive penalty for delaying emergency vehicles.
    """
    metadata = {'render_modes': ['human', 'none']}
    
    def __init__(self, sumocfg_path, tls_id, use_gui=False, max_steps=1000):
        super(SumoTrafficEnv, self).__init__()
        
        self.sumocfg_path = sumocfg_path
        self.tls_id = tls_id
        self.use_gui = use_gui
        self.max_steps = max_steps
        self.current_step = 0
        
        # Action space: e.g., 2 phases (NS-Green vs EW-Green)
        self.action_space = spaces.Discrete(2)
        
        # Observation space: 
        # [queue_length_NS, queue_length_EW, emergency_vehicle_NS, emergency_vehicle_EW]
        self.observation_space = spaces.Box(low=0, high=100, shape=(4,), dtype=np.float32)
        
        self.is_running = False

    def _start_sumo(self):
        if self.is_running:
            try:
                traci.close()
            except traci.exceptions.FatalTraCIError:
                pass
                
        binary = "sumo-gui" if self.use_gui else "sumo"
        cmd = [binary, "-c", self.sumocfg_path, "--step-length", "1.0"]
        traci.start(cmd)
        self.is_running = True

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.current_step = 0
        
        self._start_sumo()
        
        observation = self._get_obs()
        info = {}
        return observation, info

    def _get_obs(self):
        """
        Calculates the state of the intersection.
        In a real application, you map lanes to N/S/E/W directions.
        """
        if not self.is_running:
            return np.zeros(4, dtype=np.float32)
            
        try:
            # Mock observation: Count halted vehicles on controlled links
            # Real implementation would query traci.lane.getLastStepHaltingNumber(lane_id)
            lanes = traci.trafficlight.getControlledLanes(self.tls_id)
            
            queue_ns = 0
            queue_ew = 0
            ev_ns = 0
            ev_ew = 0
            
            # Simple heuristic mapping for prototype
            for i, lane in enumerate(lanes):
                halted = traci.lane.getLastStepHaltingNumber(lane)
                vehicles = traci.lane.getLastStepVehicleIDs(lane)
                has_ev = any(v.startswith("ev_") or v.startswith("amb_") for v in vehicles)
                
                if i % 2 == 0:
                    queue_ns += halted
                    ev_ns += 1 if has_ev else 0
                else:
                    queue_ew += halted
                    ev_ew += 1 if has_ev else 0
                    
            return np.array([queue_ns, queue_ew, ev_ns, ev_ew], dtype=np.float32)
        except Exception as e:
            logger.error(f"Error getting observation: {e}")
            return np.zeros(4, dtype=np.float32)

    def step(self, action):
        if not self.is_running:
            raise RuntimeError("Environment not reset")
            
        # Apply action
        # For prototype: action 0 = phase 0 (NS Green), action 1 = phase 2 (EW Green)
        phase_index = 0 if action == 0 else 2
        try:
            traci.trafficlight.setPhase(self.tls_id, phase_index)
        except Exception:
            pass # Ignore if tls_id is invalid
            
        # Advance simulation (step 5 seconds to let traffic flow)
        for _ in range(5):
            try:
                traci.simulationStep()
            except traci.exceptions.FatalTraCIError:
                break
                
        self.current_step += 5
        
        # Calculate Reward
        obs = self._get_obs()
        queue_ns, queue_ew, ev_ns, ev_ew = obs
        
        # Base penalty for total queue length (negative reward)
        reward = -(queue_ns + queue_ew)
        
        # Massive penalty if emergency vehicle is waiting
        if ev_ns > 0 and action != 0:
            reward -= 100
        if ev_ew > 0 and action != 1:
            reward -= 100
            
        terminated = self.current_step >= self.max_steps
        truncated = False
        info = {}
        
        return obs, reward, terminated, truncated, info

    def close(self):
        if self.is_running:
            try:
                traci.close()
            except traci.exceptions.FatalTraCIError:
                pass
            self.is_running = False
