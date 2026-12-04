"""
Script to test the SUMO TraCI simulation loop synchronously.
"""
import os
import sys
import django

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Setup Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from apps.simulation.models import SimulationRun
from apps.simulation.tasks import run_simulation_task
from apps.simulation.services.sumo_client import SumoClient
import logging

logging.basicConfig(level=logging.INFO)

def test_sumo_simulation():
    # Verify SUMO is accessible
    client = SumoClient(use_gui=False)
    
    sumocfg = os.path.abspath("sumo_config/city.sumocfg")
    print(f"Testing with SUMO Config: {sumocfg}")
    
    # Create a simulation run entry
    sim = SimulationRun.objects.create(
        sumo_config_path=sumocfg,
        max_steps=100,  # Just run 100 steps for the test
        step_length=1.0,
        use_gui=False
    )
    
    print(f"Created SimulationRun ID: {sim.id}")
    print("Starting simulation task synchronously...")
    
    # Run the Celery task directly (synchronously)
    # We pass the simulation ID. This will start TraCI, run 100 steps, and log vehicles.
    # Note: WebSocket broadcasting will fail gracefully if Redis is not running.
    try:
        run_simulation_task(sim.id)
        
        # Verify it completed
        sim.refresh_from_db()
        print(f"Simulation Status: {sim.status}")
        print(f"Steps completed: {sim.current_step}")
        if sim.status == "completed":
            print("[OK] Simulation test passed successfully!")
        else:
            print(f"[ERROR] Simulation failed. Error: {sim.error_message}")
            
    except Exception as e:
        print(f"[ERROR] Simulation exception: {e}")

if __name__ == "__main__":
    test_sumo_simulation()
