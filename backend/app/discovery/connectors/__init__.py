"""Permitted ATS and manual opportunity connectors."""

from app.discovery.connectors.ashby import AshbyConnector
from app.discovery.connectors.greenhouse import GreenhouseConnector
from app.discovery.connectors.lever import LeverConnector
from app.discovery.connectors.manual import ManualConnector

__all__ = [
    "AshbyConnector",
    "GreenhouseConnector",
    "LeverConnector",
    "ManualConnector",
]
