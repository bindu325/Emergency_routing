import logging
import random

logger = logging.getLogger(__name__)

try:
    import gymnasium as gym
    from gymnasium import spaces
    import numpy as np
except (ImportError, OSError) as exc:
    logger.warning("Gymnasium/NumPy unavailable (%s); using pure-Python RouteSelectionEnv.", exc)
    gym = None
    spaces = None
    np = None

_BaseEnv = gym.Env if gym is not None else object


class RouteSelectionEnv(_BaseEnv):
    """
    Environment for selecting the best route from a candidate set.
    Action: Choose index of candidate route.
    State: Features of the candidate routes (time, distance, congestion, hazard count).
    """

    def __init__(self, max_candidates=5):
        if gym is not None:
            super().__init__()
        self.max_candidates = max_candidates
        self._rng = random.Random(42)
        if spaces is not None and np is not None:
            self.action_space = spaces.Discrete(self.max_candidates)
            self.observation_space = spaces.Box(
                low=0.0, high=10000.0, shape=(self.max_candidates, 4), dtype=np.float32
            )
        else:
            self.action_space = None
            self.observation_space = None
        self.current_candidates = []

    def reset(self, seed=None, options=None):
        if gym is not None:
            super().reset(seed=seed)
        if seed is not None:
            self._rng.seed(seed)
        self.current_candidates = self._generate_mock_candidates()
        return self._get_obs(), {}

    def _generate_mock_candidates(self):
        cands = []
        for _ in range(self.max_candidates):
            cands.append(
                {
                    "time": self._rng.uniform(300, 1200),
                    "distance": self._rng.uniform(2000, 10000),
                    "congestion": self._rng.uniform(0, 10),
                    "hazards": self._rng.randint(0, 3),
                }
            )
        return cands

    def _get_obs(self):
        rows = [
            [float(c["time"]), float(c["distance"]), float(c["congestion"]), float(c["hazards"])]
            for c in self.current_candidates[: self.max_candidates]
        ]
        while len(rows) < self.max_candidates:
            rows.append([0.0, 0.0, 0.0, 0.0])
        if np is not None:
            return np.asarray(rows, dtype=np.float32)
        return rows

    def step(self, action):
        if action >= len(self.current_candidates):
            # Invalid action penalty
            return self._get_obs(), -1000.0, True, False, {}
            
        selected = self.current_candidates[action]
        
        # Reward function:
        # We want to minimize time, congestion, and hazards.
        # Negative reward for these factors.
        reward = -(selected["time"] * 1.0) - (selected["congestion"] * 50.0) - (selected["hazards"] * 200.0)
        
        # Done after one selection (contextual bandit style episode for routing)
        terminated = True
        
        return self._get_obs(), reward, terminated, False, {"selected_route_metrics": selected}
