"""
Settings interface wrapper for core layer.
"""
from app.config import get_settings, Settings

# TODO: Define settings interfaces if separate settings are required in Core
__all__ = ["get_settings", "Settings"]
