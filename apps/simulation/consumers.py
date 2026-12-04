"""
WebSocket consumer for streaming live simulation data to the dashboard.
"""
import logging

from channels.generic.websocket import AsyncJsonWebsocketConsumer

logger = logging.getLogger(__name__)


class SimulationConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket consumer that streams live simulation updates to connected clients.

    Clients connect to: ws://host/ws/simulation/
    Updates are pushed from Celery tasks via the Redis channel layer.
    """

    SIMULATION_GROUP = "simulation_live"

    async def connect(self):
        """Accept WebSocket connection and join the simulation group."""
        await self.channel_layer.group_add(self.SIMULATION_GROUP, self.channel_name)
        await self.accept()
        logger.info(f"WebSocket client connected: {self.channel_name}")

        # Send initial connection confirmation
        await self.send_json({
            "type": "connection.established",
            "message": "Connected to simulation feed",
        })

    async def disconnect(self, close_code):
        """Leave the simulation group on disconnect."""
        await self.channel_layer.group_discard(self.SIMULATION_GROUP, self.channel_name)
        logger.info(
            f"WebSocket client disconnected: {self.channel_name} (code={close_code})")

    async def receive_json(self, content, **kwargs):
        """Handle incoming messages from the client (e.g., control commands)."""
        msg_type = content.get("type", "")

        if msg_type == "ping":
            await self.send_json({"type": "pong"})
        elif msg_type == "subscribe":
            # Client can subscribe to specific emergency updates
            emergency_id = content.get("emergency_id")
            if emergency_id:
                group_name = f"emergency_{emergency_id}"
                await self.channel_layer.group_add(group_name, self.channel_name)
                await self.send_json({
                    "type": "subscribed",
                    "emergency_id": emergency_id,
                })

    # ──── Handlers for messages sent from the Celery task ────

    async def simulation_update(self, event):
        """Handle simulation step update — forward to WebSocket client."""
        await self.send_json({
            "type": "simulation.update",
            "step": event.get("step"),
            "vehicles": event.get("vehicles", []),
            "signals": event.get("signals", []),
            "routes": event.get("routes", []),
            "emergencies": event.get("emergencies", []),
            "corridors": event.get("corridors", []),
            "traffic_control": event.get("traffic_control", {}),
            "genai_insight": event.get("genai"),
        })

    async def simulation_status(self, event):
        """Handle simulation status change (started, completed, failed)."""
        await self.send_json({
            "type": "simulation.status",
            "status": event.get("status"),
            "message": event.get("message", ""),
        })

    async def emergency_update(self, event):
        """Handle emergency-specific update."""
        await self.send_json({
            "type": "emergency.update",
            "emergency_id": event.get("emergency_id"),
            "status": event.get("status"),
            "route": event.get("route"),
            "hospital": event.get("hospital"),
            "reroute_reason": event.get("reroute_reason"),
        })
