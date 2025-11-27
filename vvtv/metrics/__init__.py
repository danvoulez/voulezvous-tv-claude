"""
Metrics — Métricas e painéis
Coleta métricas e expõe painéis
"""

from .collector import MetricsCollector
from .dashboard import Dashboard

__all__ = ["MetricsCollector", "Dashboard"]
