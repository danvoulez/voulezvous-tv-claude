"""
Fila de transmissão — Gerencia ordem de reprodução
"""

import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from loguru import logger
from filelock import FileLock

from ..scheduler.models import ScheduledContent


class TransmissionQueue:
    """
    Fila de transmissão 24/7.
    Mantém buffer de conteúdo pronto para transmitir.
    """

    def __init__(self, queue_path: str = "./storage/queue"):
        self.queue_path = Path(queue_path)
        self.queue_path.mkdir(parents=True, exist_ok=True)

        self.queue_file = self.queue_path / "queue.json"
        self.lock = FileLock(str(self.queue_file) + ".lock")

        self.queue: List[Dict[str, Any]] = []
        self._load_queue()

    def add(self, content: ScheduledContent, file_path: Path):
        """Adiciona conteúdo à fila"""

        with self.lock:
            item = {
                "id": content.metadata.id,
                "title": content.metadata.title,
                "file_path": str(file_path),
                "duration_seconds": content.metadata.duration_seconds,
                "content_type": content.metadata.content_type.value,
                "scheduled_time": content.slot.start_time.isoformat(),
                "added_at": datetime.now().isoformat()
            }

            self.queue.append(item)
            self._save_queue()

            logger.info(f"Added to queue: {content.metadata.title}")

    def get_next(self) -> Optional[Dict[str, Any]]:
        """Retorna próximo item da fila (sem remover)"""

        with self.lock:
            if self.queue:
                return self.queue[0]
            return None

    def pop(self) -> Optional[Dict[str, Any]]:
        """Remove e retorna próximo item da fila"""

        with self.lock:
            if self.queue:
                item = self.queue.pop(0)
                self._save_queue()
                logger.info(f"Popped from queue: {item['title']}")
                return item
            return None

    def peek(self, count: int = 10) -> List[Dict[str, Any]]:
        """Visualiza próximos N items sem remover"""

        with self.lock:
            return self.queue[:count]

    def get_buffer_duration(self) -> int:
        """Retorna duração total do buffer em minutos"""

        with self.lock:
            total_seconds = sum(item["duration_seconds"] for item in self.queue)
            return int(total_seconds / 60)

    def _load_queue(self):
        """Carrega fila do arquivo"""

        if self.queue_file.exists():
            with self.lock:
                self.queue = json.loads(self.queue_file.read_text())

    def _save_queue(self):
        """Salva fila no arquivo"""

        with self.lock:
            self.queue_file.write_text(json.dumps(self.queue, indent=2))

    def get_stats(self) -> Dict[str, Any]:
        """Estatísticas da fila"""

        return {
            "queue_size": len(self.queue),
            "buffer_minutes": self.get_buffer_duration(),
            "next_item": self.queue[0]["title"] if self.queue else None
        }
