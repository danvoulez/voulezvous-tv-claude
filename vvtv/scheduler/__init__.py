"""
Scheduler — Escolha T-4h
Seleciona conteúdo 4 horas antes da janela livre
"""

from .engine import SchedulerEngine
from .strategy import SchedulingStrategy, BalancedStrategy, QualityFirstStrategy

__all__ = ["SchedulerEngine", "SchedulingStrategy", "BalancedStrategy", "QualityFirstStrategy"]
