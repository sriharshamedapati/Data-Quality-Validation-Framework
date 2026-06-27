"""
Data Connectors package.
Provides strategy-pattern connectors for loading data from various sources.
"""

from .connectors import BaseConnector, CSVConnector, InMemoryConnector

__all__ = ["BaseConnector", "CSVConnector", "InMemoryConnector"]
