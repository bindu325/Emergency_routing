"""
RL Training pipeline using Stable Baselines 3.
"""
import os
import logging
from celery import shared_task

logger = logging.getLogger(__name__)

@shared_task(bind=True, name="intelligence.train_rl_model")
def train_rl_model_task(self, training_run_id):
    """
    Celery task that trains an RL model using PPO and logs progress to the DB.
    """
    try:
        from stable_baselines3 import PPO
        from stable_baselines3.common.callbacks import BaseCallback
        from apps.intelligence.models import TrainingRun, RLModelVersion
        from apps.intelligence.rl_environment import SumoTrafficEnv
    except (ImportError, OSError) as e:
        logger.error(f"RL dependencies unavailable (stable-baselines3, torch, gymnasium): {e}")
        return

    try:
        run = TrainingRun.objects.get(id=training_run_id)
        run.status = TrainingRun.Status.RUNNING
        run.celery_task_id = self.request.id or ""
        run.save()
        
        # Define Environment
        sumocfg = os.path.abspath(run.simulation_config)
        # We assume a specific traffic light ID exists in the network
        tls_id = "cluster_10017803032_11184899003" # Example from earlier netconvert output
        
        env = SumoTrafficEnv(sumocfg_path=sumocfg, tls_id=tls_id, max_steps=run.total_timesteps)
        
        # Define Callback to log progress
        class DjangoLoggingCallback(BaseCallback):
            def __init__(self, run_obj, verbose=0):
                super().__init__(verbose)
                self.run_obj = run_obj
                
            def _on_step(self) -> bool:
                # Update DB every 100 steps
                if self.num_timesteps % 100 == 0:
                    self.run_obj.current_timestep = self.num_timesteps
                    self.run_obj.save(update_fields=['current_timestep'])
                return True

        # Initialize PPO Model
        model = PPO("MlpPolicy", env, verbose=1)
        
        # Train
        logger.info(f"Starting PPO training for {run.total_timesteps} timesteps...")
        callback = DjangoLoggingCallback(run)
        model.learn(total_timesteps=run.total_timesteps, callback=callback)
        
        # Save Model
        models_dir = os.path.abspath("media/models")
        os.makedirs(models_dir, exist_ok=True)
        model_path = os.path.join(models_dir, f"ppo_traffic_{run.id}.zip")
        model.save(model_path)
        
        # Create Model Version Record
        RLModelVersion.objects.create(
            version_name=f"v_run_{run.id}",
            file_path=model_path,
            is_active=True,
            training_run=run,
            metrics={"final_reward": env.unwrapped.current_step} # Simplified metric
        )
        
        run.status = TrainingRun.Status.COMPLETED
        run.save()
        env.close()
        
        logger.info(f"Training completed successfully. Model saved to {model_path}")

    except Exception as e:
        logger.exception("Training failed")
        if 'run' in locals():
            run.status = TrainingRun.Status.FAILED
            run.error_message = str(e)
            run.save()
        if 'env' in locals():
            env.close()
