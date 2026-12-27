"""
services/connection_manager.py — WebSocket connection manager.

Tracks all active WebSocket connections keyed by trip_id.
Any agent node in the LangGraph pipeline calls manager.broadcast(trip_id, msg)
to push a status update to every browser tab watching that trip.
"""

import json
import logging
from collections import defaultdict

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages a set of WebSocket connections per trip_id.

    Design note: Using a defaultdict(list) so multiple browser tabs
    watching the same trip all receive updates simultaneously.
    """

    def __init__(self) -> None:
        # trip_id → list of active WebSocket connections
        self.active: dict[str, list[WebSocket]] = defaultdict(list)

    async def connect(self, trip_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active[trip_id].append(websocket)
        logger.info(f"WS connected: trip={trip_id}, total={len(self.active[trip_id])}")

    def disconnect(self, trip_id: str, websocket: WebSocket) -> None:
        if websocket in self.active[trip_id]:
            self.active[trip_id].remove(websocket)
        logger.info(f"WS disconnected: trip={trip_id}, remaining={len(self.active[trip_id])}")

    async def broadcast(self, trip_id: str, message: dict) -> None:
        """
        Send a JSON message to all WebSocket clients watching trip_id.
        Silently removes stale connections that raise on send.
        """
        stale = []
        for ws in self.active.get(trip_id, []):
            try:
                await ws.send_text(json.dumps(message))
            except Exception as exc:
                logger.warning(f"WS send failed for trip={trip_id}: {exc}")
                stale.append(ws)
        # Clean up any dead connections
        for ws in stale:
            self.disconnect(trip_id, ws)
