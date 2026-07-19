"""
Event Dispatcher
Provides a simple event emitter interface for decoupling domains.
"""
import logging
from typing import Callable, Dict, List, Any
import asyncio

logger = logging.getLogger(__name__)

class EventEmitter:
    def __init__(self):
        self._listeners: Dict[str, List[Callable[[Dict[str, Any]], None]]] = {}

    def on(self, event_name: str, callback: Callable[[Dict[str, Any]], None]) -> None:
        if event_name not in self._listeners:
            self._listeners[event_name] = []
        self._listeners[event_name].append(callback)

    def emit(self, event_name: str, payload: Dict[str, Any]) -> None:
        logger.info(f"Event emitted: {event_name}")
        listeners = self._listeners.get(event_name, [])
        for listener in listeners:
            try:
                if asyncio.iscoroutinefunction(listener):
                    asyncio.create_task(listener(payload))
                else:
                    listener(payload)
            except Exception as e:
                logger.error(f"Error executing listener for event {event_name}: {e}")

event_bus = EventEmitter()
