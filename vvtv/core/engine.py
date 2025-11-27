"""
VVTV Engine — Motor principal
Orquestra todos os componentes do sistema
"""

import os
import yaml
import asyncio
import time
import threading
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from loguru import logger
from apscheduler.schedulers.background import BackgroundScheduler

from ..discovery import DiscoveryEngine, ContentCatalog
from ..scheduler import SchedulerEngine
from ..curator import CuratorEngine
from ..downloader import DownloaderEngine
from ..quality import QualityProcessor, QualityStandards
from ..transmission import TransmissionQueue, Streamer
from ..learning import LearningEngine
from ..metrics import MetricsCollector, Dashboard


class VVTVEngine:
    """
    Motor principal da VVTV.
    Orquestra todos os componentes.
    """

    def __init__(self, config_path: str = "./vvtv/config/owner_card.yaml"):
        # Carregar configuração
        self.config_path = Path(config_path)
        self.owner_card = self._load_config()

        logger.info("Initializing VVTV Engine")

        # Criar componentes
        self.catalog = ContentCatalog()
        self.discovery = DiscoveryEngine(
            catalog=self.catalog,
            owner_card=self.owner_card
        )
        self.scheduler = SchedulerEngine(
            catalog=self.catalog,
            owner_card=self.owner_card
        )
        self.curator = CuratorEngine(
            owner_card=self.owner_card
        )
        self.downloader = DownloaderEngine()

        # Quality
        quality_config = self.owner_card.get("quality", {})
        standards = QualityStandards(
            min_resolution_width=1280,
            min_resolution_height=720,
            **quality_config.get("video", {}),
            **quality_config.get("audio", {})
        )
        self.quality = QualityProcessor(standards=standards)

        # Transmission
        self.queue = TransmissionQueue()

        stream_url = os.getenv("STREAM_URL", "rtmp://localhost/live")
        stream_key = os.getenv("STREAM_KEY")
        self.streamer = Streamer(stream_url=stream_url, stream_key=stream_key)

        # Learning
        self.learning = LearningEngine(owner_card=self.owner_card)

        # Metrics
        self.metrics = MetricsCollector()
        self.dashboard = Dashboard(self.metrics)

        # Scheduler para tarefas periódicas
        self.scheduler_bg = BackgroundScheduler()

        self.running = False

    def _load_config(self) -> Dict[str, Any]:
        """Carrega configuração do Cartão do Dono"""

        if not self.config_path.exists():
            # Tentar arquivo example
            example_path = self.config_path.parent / "owner_card.example.yaml"
            if example_path.exists():
                logger.warning(f"Using example config: {example_path}")
                self.config_path = example_path
            else:
                raise FileNotFoundError(f"Config not found: {self.config_path}")

        with self.config_path.open() as f:
            config = yaml.safe_load(f)

        logger.info(f"Loaded config: {self.config_path}")
        return config

    def start(self):
        """Inicia o motor"""

        logger.info("╔═══════════════════════════════════════╗")
        logger.info("║   VVTV — TV 24/7 Autônoma STARTING   ║")
        logger.info("╚═══════════════════════════════════════╝")

        self.running = True

        # Agendar tarefas periódicas
        self._schedule_tasks()

        # Iniciar scheduler
        self.scheduler_bg.start()

        # Iniciar dashboard em thread separada
        dashboard_thread = threading.Thread(target=self.dashboard.run, daemon=True)
        dashboard_thread.start()

        # Iniciar transmission loop em thread
        transmission_thread = threading.Thread(target=self._transmission_loop, daemon=True)
        transmission_thread.start()

        # Loop principal de métricas
        try:
            while self.running:
                self._update_metrics()
                time.sleep(10)  # Atualizar a cada 10s

        except KeyboardInterrupt:
            logger.info("Shutting down...")
            self.stop()

    def stop(self):
        """Para o motor"""

        logger.info("Stopping VVTV Engine")
        self.running = False

        self.scheduler_bg.shutdown()
        self.streamer.stop()

        logger.info("VVTV Engine stopped")

    def _schedule_tasks(self):
        """Agenda tarefas periódicas"""

        # Discovery contínua (a cada 5 minutos)
        self.scheduler_bg.add_job(
            self._discovery_cycle,
            'interval',
            minutes=5,
            id='discovery'
        )

        # Scheduler T-4h (a cada 1 hora)
        self.scheduler_bg.add_job(
            self._scheduler_t4h,
            'interval',
            hours=1,
            id='scheduler_t4h'
        )

        # Aprendizado D+1 (todo dia às 4h)
        learning_time = self.owner_card.get("learning", {}).get("daily_review_time", "04:00")
        hour, minute = map(int, learning_time.split(":"))

        self.scheduler_bg.add_job(
            self._daily_learning,
            'cron',
            hour=hour,
            minute=minute,
            id='daily_learning'
        )

        logger.info("Scheduled periodic tasks")

    def _discovery_cycle(self):
        """Ciclo de descoberta"""

        try:
            logger.info("Running discovery cycle")
            # TODO: Implementar ciclo completo
            # self.discovery._discovery_cycle()

            # Atualizar métrica
            stats = self.catalog.get_stats()
            self.metrics.record("discoveries_total", stats.get("total_videos", 0) + stats.get("total_music", 0))

        except Exception as e:
            logger.error(f"Discovery cycle error: {e}")

    def _scheduler_t4h(self):
        """Scheduler T-4h"""

        try:
            logger.info("Running T-4h scheduler")
            self.scheduler.schedule_t_minus_4h()

            # Processar schedules pendentes
            self._process_schedules()

        except Exception as e:
            logger.error(f"Scheduler T-4h error: {e}")

    def _process_schedules(self):
        """
        Processa schedules agendados:
        1. Revisa com Curator
        2. Baixa conteúdo
        3. Processa qualidade
        4. Adiciona à fila
        """

        # TODO: Implementar processamento completo
        # Por enquanto, placeholder

        logger.info("Processing schedules (placeholder)")

    async def _download_and_process(self, schedule):
        """Download e processamento de um schedule"""

        # Revisar com curator
        modified_schedule, decisions = self.curator.review_and_adjust(schedule)

        # Para cada item do schedule
        for scheduled_content in modified_schedule.content:
            # Adicionar tarefa de download
            task = self.downloader.add_task(scheduled_content.metadata)

            # Download
            result = await self.downloader.download(task)

            if result.success:
                # Processar qualidade
                report = self.quality.analyze(result.output_path)

                if self.quality.validate(report):
                    # Processar
                    processed_path = self.quality.process(result.output_path, report)

                    # Adicionar à fila
                    self.queue.add(scheduled_content, processed_path)

                    logger.info(f"Added to transmission queue: {scheduled_content.metadata.title}")
                else:
                    logger.warning(f"Quality validation failed: {scheduled_content.metadata.title}")
            else:
                logger.error(f"Download failed: {scheduled_content.metadata.title}")

    def _transmission_loop(self):
        """Loop de transmissão contínua"""

        logger.info("Starting transmission loop")

        while self.running:
            # Obter próximo item
            item = self.queue.pop()

            if item:
                file_path = Path(item["file_path"])

                if file_path.exists():
                    # Transmitir
                    self.streamer.stream_file(file_path)
                else:
                    logger.error(f"File not found: {file_path}")

            else:
                # Fila vazia — modo emergência
                logger.warning("Queue empty! Entering emergency mode")
                time.sleep(10)

    def _daily_learning(self):
        """Aprendizado diário"""

        try:
            logger.info("Running daily learning")

            # Coletar métricas do dia
            metrics = self.metrics.get_summary()["metrics"]

            # Revisar e sugerir ajustes
            adjustments = self.learning.daily_review(metrics)

            # Aplicar ajustes (com A/B testing se configurado)
            for adjustment in adjustments:
                if adjustment["confidence"] >= 0.75:
                    self.learning.apply_adjustment(adjustment)

        except Exception as e:
            logger.error(f"Daily learning error: {e}")

    def _update_metrics(self):
        """Atualiza métricas do sistema"""

        try:
            # Catalog
            catalog_stats = self.catalog.get_stats()
            self.metrics.record("catalog_total", catalog_stats.get("total_videos", 0) + catalog_stats.get("total_music", 0))

            # Discovery
            discovery_stats = self.discovery.get_stats()
            self.metrics.record("discoveries_today", discovery_stats.get("discoveries_today", 0))

            # Queue
            queue_stats = self.queue.get_stats()
            self.metrics.record("buffer_minutes", queue_stats["buffer_minutes"])
            self.metrics.record("queue_size", queue_stats["queue_size"])

            # Downloader
            if hasattr(self.downloader, 'get_stats'):
                dl_stats = self.downloader.get_stats()
                self.metrics.record("downloads_total", dl_stats["completed"])
                self.metrics.record("downloads_successful", dl_stats["successful"])
                self.metrics.record("download_success_rate", dl_stats["success_rate"])

            # Stream
            self.metrics.record("stream_active", self.streamer.is_streaming)

        except Exception as e:
            logger.error(f"Metrics update error: {e}")

    def get_status(self) -> Dict[str, Any]:
        """Retorna status geral do sistema"""

        return {
            "running": self.running,
            "health": self.metrics.calculate_health(),
            "catalog": self.catalog.get_stats(),
            "discovery": self.discovery.get_stats(),
            "queue": self.queue.get_stats(),
            "stream_active": self.streamer.is_streaming,
            "timestamp": datetime.now().isoformat()
        }
