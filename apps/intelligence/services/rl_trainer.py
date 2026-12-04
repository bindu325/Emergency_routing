import json
import logging
import math
import os
import random
from types import SimpleNamespace

logger = logging.getLogger(__name__)

_FEATURE_SCALE = (1200.0, 10000.0, 10.0, 3.0)


def _get_ppo_cls():
    """Lazily import Stable-Baselines3 PPO so blocked or missing DLLs never crash Django."""
    try:
        from stable_baselines3 import PPO

        return PPO
    except (ImportError, OSError) as exc:
        logger.warning("Stable-Baselines3 PPO unavailable (%s); using pure-Python RL policy.", exc)
        return None


class _ReinforcePolicyModel:
    """Zero-C-extension REINFORCE contextual-bandit policy compatible with RouteSelectionEnv."""

    def __init__(self, weights=None, max_candidates=5):
        self.weights = [float(x) for x in weights] if weights is not None else [0.0, 0.0, 0.0, 0.0]
        self.observation_space = SimpleNamespace(shape=(int(max_candidates), 4))

    @staticmethod
    def _softmax(logits):
        max_l = max(logits) if logits else 0.0
        exps = [math.exp(max(-20.0, min(20.0, x - max_l))) for x in logits]
        total = sum(exps) or 1.0
        return [e / total for e in exps]

    @staticmethod
    def _to_rows(obs):
        rows = []
        for row in obs:
            rows.append([float(row[j]) / _FEATURE_SCALE[j] for j in range(4)])
        return rows

    def fit(self, env, total_timesteps=1024, lr=0.18, seed=42):
        rng = random.Random(seed)
        baseline = None
        for step in range(max(1, int(total_timesteps))):
            obs, _ = env.reset(seed=seed + step)
            rows = self._to_rows(obs)
            logits = [sum(r[j] * self.weights[j] for j in range(4)) for r in rows]
            probs = self._softmax(logits)

            # Sample action according to softmax policy
            pick = rng.random()
            cum = 0.0
            action = len(probs) - 1
            for idx, p in enumerate(probs):
                cum += p
                if pick <= cum:
                    action = idx
                    break

            _, reward, _, _, _ = env.step(action)
            reward_f = float(reward)
            baseline = reward_f if baseline is None else (0.95 * baseline + 0.05 * reward_f)
            advantage = max(-4.0, min(4.0, (reward_f - baseline) / 250.0))

            for j in range(4):
                expected_f = sum(probs[k] * rows[k][j] for k in range(len(rows)))
                grad_logp = rows[action][j] - expected_f
                self.weights[j] = max(-10.0, min(10.0, self.weights[j] + lr * advantage * grad_logp))
        return self

    def predict(self, obs, deterministic=True):
        rows = self._to_rows(obs)
        logits = [sum(r[j] * self.weights[j] for j in range(4)) for r in rows]
        if deterministic:
            best_idx = max(range(len(logits)), key=lambda i: logits[i]) if logits else 0
            return int(best_idx), None
        probs = self._softmax(logits)
        pick = random.random()
        cum = 0.0
        for idx, p in enumerate(probs):
            cum += p
            if pick <= cum:
                return int(idx), None
        return 0, None

    def save(self, path):
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "weights": self.weights,
                    "max_candidates": self.observation_space.shape[0],
                },
                fh,
            )

    @classmethod
    def load(cls, path):
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return cls(weights=data.get("weights"), max_candidates=data.get("max_candidates", 5))


class RLTrainer:
    def __init__(self, model_dir="ml_models"):
        self.model_dir = model_dir
        os.makedirs(self.model_dir, exist_ok=True)
        self.model_path = os.path.join(self.model_dir, "routing_ppo_model.zip")
        self.fallback_model_path = os.path.join(self.model_dir, "routing_ppo_policy.json")
        self.backend = "sb3-ppo"
        self.active_model_path = self.model_path

    def train(self, total_timesteps=10000):
        from apps.intelligence.services.rl_routing_env import RouteSelectionEnv

        logger.info("Starting RL training for %s timesteps...", total_timesteps)
        env = RouteSelectionEnv()
        ppo_cls = _get_ppo_cls()
        if ppo_cls is not None:
            import torch as th
            from stable_baselines3.common.torch_layers import BaseFeaturesExtractor

            class _ScaledRouteExtractor(BaseFeaturesExtractor):
                def __init__(self, obs_space):
                    super().__init__(obs_space, features_dim=obs_space.shape[0] * obs_space.shape[1])
                    self.register_buffer("scale", th.tensor(_FEATURE_SCALE, dtype=th.float32))

                def forward(self, obs):
                    return (obs / self.scale).reshape(obs.shape[0], -1)

            n_steps = max(64, min(256, int(total_timesteps) // 4))
            model = ppo_cls(
                "MlpPolicy",
                env,
                policy_kwargs={"features_extractor_class": _ScaledRouteExtractor},
                learning_rate=3e-3,
                n_steps=n_steps,
                batch_size=min(64, n_steps),
                n_epochs=10,
                gamma=0.0,
                seed=42,
                verbose=0,
            )
            model.learn(total_timesteps=total_timesteps)
            model.save(self.model_path)
            self.backend = "sb3-ppo"
            self.active_model_path = self.model_path
            logger.info("SB3 PPO model saved to %s", self.model_path)
            return

        model = _ReinforcePolicyModel(max_candidates=env.max_candidates).fit(
            env, total_timesteps=total_timesteps
        )
        model.save(self.fallback_model_path)
        self.backend = "python-policy-gradient"
        self.active_model_path = self.fallback_model_path
        logger.info("Policy-gradient RL model saved to %s", self.fallback_model_path)

    def load_model(self):
        ppo_cls = _get_ppo_cls()
        if ppo_cls is not None and os.path.exists(self.model_path):
            try:
                self.backend = "sb3-ppo"
                self.active_model_path = self.model_path
                return ppo_cls.load(self.model_path)
            except (ImportError, OSError, RuntimeError) as exc:
                logger.warning(
                    "Failed to load SB3 checkpoint %s (%s); checking JSON policy.", self.model_path, exc
                )

        if os.path.exists(self.fallback_model_path):
            self.backend = "python-policy-gradient"
            self.active_model_path = self.fallback_model_path
            return _ReinforcePolicyModel.load(self.fallback_model_path)
        return None

    def predict_best_route(self, candidate_features):
        """
        Takes candidate features (list of dicts) and returns the index of the best route.
        """
        model = self.load_model()
        if not model:
            logger.info("Trained RL checkpoint absent; using deterministic fallback.")
            return 0

        target_shape = getattr(model.observation_space, "shape", (len(candidate_features), 4))
        max_rows = target_shape[0]
        obs = [
            [
                float(c.get("time", 0)),
                float(c.get("distance", 0)),
                float(c.get("congestion", 0)),
                float(c.get("hazards", 0)),
            ]
            for c in candidate_features[:max_rows]
        ]

        if self.backend == "sb3-ppo":
            import numpy as np

            # Pad unused candidate slots with high-cost sentinel bounds so dummy rows never win argmax.
            while len(obs) < max_rows:
                obs.append([10000.0, 10000.0, 10.0, 3.0])
            obs = np.asarray(obs, dtype=np.float32)

        action, _states = model.predict(obs, deterministic=True)
        idx = int(action)
        return idx if idx < len(candidate_features) else 0
