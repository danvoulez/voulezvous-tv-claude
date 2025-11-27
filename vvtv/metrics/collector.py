"""
Metrics Collector — Coleta métricas do sistema
"""

import json
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
from loguru import logger


class MetricsCollector:
    """
    Coleta e armazena métricas do sistema.
    """

    def __init__(self, storage_path: str = "./storage/metrics"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        self.current_metrics = {}

    def record(self, name: str, value: Any, tags: Dict[str, str] = None):
        """Registra uma métrica"""

        metric = {
            "name": name,
            "value": value,
            "tags": tags or {},
            "timestamp": datetime.now().isoformat()
        }

        self.current_metrics[name] = value

        # Salvar em arquivo diário
        date_str = datetime.now().strftime("%Y%m%d")
        metrics_file = self.storage_path / f"metrics_{date_str}.jsonl"

        with metrics_file.open("a") as f:
            f.write(json.dumps(metric) + "\n")

    def get(self, name: str) -> Any:
        """Retorna valor atual de uma métrica"""
        return self.current_metrics.get(name)

    def get_summary(self) -> Dict[str, Any]:
        """Retorna resumo das métricas atuais"""
        return {
            "timestamp": datetime.now().isoformat(),
            "metrics": self.current_metrics
        }

    def calculate_health(self) -> float:
        """Calcula saúde geral do sistema (0-1)"""

        health_factors = []

        # Buffer de transmissão
        buffer_min = self.current_metrics.get("buffer_minutes", 0)
        if buffer_min >= 120:
            health_factors.append(1.0)
        elif buffer_min >= 60:
            health_factors.append(0.8)
        elif buffer_min >= 30:
            health_factors.append(0.6)
        else:
            health_factors.append(0.3)

        # Taxa de sucesso de downloads
        download_success = self.current_metrics.get("download_success_rate", 0)
        health_factors.append(download_success)

        # Qualidade média
        avg_quality = self.current_metrics.get("avg_quality_score", 0)
        health_factors.append(avg_quality)

        # Stream ativo
        stream_active = self.current_metrics.get("stream_active", False)
        health_factors.append(1.0 if stream_active else 0.0)

        # Saúde geral
        if health_factors:
            return sum(health_factors) / len(health_factors)

        return 0.0
