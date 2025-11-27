"""
Learning Engine — Aprendizado diário (D+1)
"""

import json
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime, timedelta
from loguru import logger


class LearningEngine:
    """
    Motor de aprendizado D+1.
    Analisa métricas diárias e faz micro-ajustes.
    """

    def __init__(
        self,
        owner_card: Dict[str, Any],
        storage_path: str = "./storage/learning"
    ):
        self.owner_card = owner_card
        self.learning_config = owner_card.get("learning", {})

        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        self.adjustments_file = self.storage_path / "adjustments.json"
        self.history_file = self.storage_path / "history.jsonl"

        self.enabled = self.learning_config.get("enabled", True)

    def daily_review(self, metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Revisão diária — analisa métricas e sugere ajustes.
        """
        if not self.enabled:
            logger.info("Learning disabled")
            return []

        logger.info("Starting daily review")

        adjustments = []

        # Analisar retenção
        retention_rate = metrics.get("retention_rate", 0)
        if retention_rate < 0.6:  # Abaixo de 60%
            adjustments.append({
                "type": "theme_weights",
                "action": "increase_variety",
                "reason": f"Low retention: {retention_rate:.2f}",
                "confidence": 0.7
            })

        # Analisar skip rate
        skip_rate = metrics.get("skip_rate", 0)
        if skip_rate > 0.3:  # Mais de 30% pulando
            adjustments.append({
                "type": "quality_thresholds",
                "action": "increase_min_quality",
                "reason": f"High skip rate: {skip_rate:.2f}",
                "confidence": 0.75
            })

        # Analisar variedade
        variety_score = metrics.get("variety_score", 0)
        if variety_score < 0.5:
            adjustments.append({
                "type": "theme_weights",
                "action": "balance_themes",
                "reason": f"Low variety: {variety_score:.2f}",
                "confidence": 0.8
            })

        # Salvar histórico
        self._save_history({
            "date": datetime.now().isoformat(),
            "metrics": metrics,
            "adjustments": adjustments
        })

        logger.info(f"Daily review complete: {len(adjustments)} adjustments suggested")

        return adjustments

    def apply_adjustment(self, adjustment: Dict[str, Any], test_mode: bool = True):
        """
        Aplica um ajuste (com ou sem teste A/B).
        """
        logger.info(f"Applying adjustment: {adjustment['type']} - {adjustment['action']}")

        # TODO: Implementar aplicação real de ajustes
        # Por enquanto, apenas registra

        # Salvar ajuste aplicado
        self._save_adjustment(adjustment)

    def _save_adjustment(self, adjustment: Dict[str, Any]):
        """Salva ajuste aplicado"""

        adjustments = []
        if self.adjustments_file.exists():
            adjustments = json.loads(self.adjustments_file.read_text())

        adjustments.append({
            **adjustment,
            "applied_at": datetime.now().isoformat()
        })

        self.adjustments_file.write_text(json.dumps(adjustments, indent=2))

    def _save_history(self, record: Dict[str, Any]):
        """Salva histórico de revisões"""

        with self.history_file.open("a") as f:
            f.write(json.dumps(record) + "\n")
