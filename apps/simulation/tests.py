from django.test import TestCase
from apps.simulation.models import SimulationRun
import os
from django.conf import settings


class SimulationModelTests(TestCase):
    def test_simulation_run_creation(self):
        """Test that a SimulationRun can be created."""
        sim = SimulationRun.objects.create(
            sumo_config_path="sumo_config/city.sumocfg",
            max_steps=100,
            step_length=1.0,
            use_gui=False
        )
        self.assertEqual(sim.status, SimulationRun.Status.PENDING)
        self.assertEqual(sim.max_steps, 100)
        self.assertEqual(sim.use_gui, False)

    def test_sumo_config_exists(self):
        """Test that the generated SUMO config file actually exists."""
        config_path = os.path.join(
            settings.BASE_DIR, "sumo_config", "city.sumocfg")
        self.assertTrue(os.path.exists(config_path),
                        "city.sumocfg does not exist in sumo_config/")

    def test_sumo_network_exists(self):
        """Test that the generated SUMO network file actually exists."""
        net_path = os.path.join(
            settings.BASE_DIR, "sumo_config", "koramangala.net.xml")
        self.assertTrue(os.path.exists(net_path),
                        "koramangala.net.xml does not exist in sumo_config/")
