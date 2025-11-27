"""
Download Engine — Orquestra downloads via browser automation
"""

import os
import asyncio
import hashlib
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime
from loguru import logger

try:
    from playwright.async_api import async_playwright, Browser, Page
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning("Playwright not available - browser automation disabled")

from .models import (
    DownloadTask, DownloadResult, DownloadStatus,
    DownloadMethod, FailureReason, DownloadEvidence
)
from ..discovery.models import ContentMetadata


class DownloaderEngine:
    """
    Motor de download via browser automation.
    Garante captura de HD real.
    """

    def __init__(
        self,
        download_path: str = "./downloads",
        headless: bool = True,
        timeout: int = 60
    ):
        self.download_path = Path(download_path)
        self.download_path.mkdir(parents=True, exist_ok=True)

        self.headless = headless
        self.timeout = timeout

        # Task queue
        self.pending_tasks: List[DownloadTask] = []
        self.active_tasks: Dict[str, DownloadTask] = {}
        self.completed_tasks: List[DownloadResult] = []

        # Browser instance (criado quando necessário)
        self.browser: Optional[Browser] = None

    async def initialize(self):
        """Inicializa browser"""
        if not PLAYWRIGHT_AVAILABLE:
            raise RuntimeError("Playwright not installed")

        if self.browser is None:
            playwright = await async_playwright().start()
            self.browser = await playwright.chromium.launch(headless=self.headless)
            logger.info("Browser initialized")

    async def shutdown(self):
        """Fecha browser"""
        if self.browser:
            await self.browser.close()
            self.browser = None
            logger.info("Browser closed")

    def add_task(self, metadata: ContentMetadata) -> DownloadTask:
        """Adiciona tarefa de download"""

        task = DownloadTask(
            id=metadata.id,
            metadata=metadata,
            url=str(metadata.url),
            require_hd=True,
            timeout_seconds=self.timeout
        )

        self.pending_tasks.append(task)
        logger.info(f"Added download task: {metadata.title}")

        return task

    async def download(self, task: DownloadTask) -> DownloadResult:
        """
        Executa download de uma tarefa.
        Usa browser automation para garantir HD real.
        """
        logger.info(f"Starting download: {task.metadata.title}")

        task.status = DownloadStatus.IN_PROGRESS
        task.started_at = datetime.now()
        task.attempts += 1

        self.active_tasks[task.id] = task

        try:
            # Tentar browser capture primeiro
            result = await self._browser_capture(task)

            if result.success:
                task.status = DownloadStatus.COMPLETED
            else:
                # Fallback para yt-dlp se browser falhar
                logger.info(f"Browser capture failed, trying yt-dlp fallback")
                result = await self._ytdlp_fallback(task)

        except Exception as e:
            logger.error(f"Download failed: {e}")
            result = DownloadResult(
                task_id=task.id,
                success=False,
                status=DownloadStatus.FAILED,
                failure_reason=FailureReason.UNKNOWN,
                error_message=str(e),
                download_method=DownloadMethod.BROWSER_CAPTURE,
                started_at=task.started_at
            )

        # Atualizar tarefa
        task.status = result.status
        task.completed_at = datetime.now()
        task.output_path = str(result.output_path) if result.output_path else None
        task.actual_quality = result.actual_quality
        task.file_size_mb = result.file_size_mb
        task.download_method = result.download_method

        # Mover para completed
        self.active_tasks.pop(task.id, None)
        self.completed_tasks.append(result)

        logger.info(
            f"Download {'completed' if result.success else 'failed'}: "
            f"{task.metadata.title} ({result.elapsed_seconds:.1f}s)"
        )

        return result

    async def _browser_capture(self, task: DownloadTask) -> DownloadResult:
        """
        Captura usando browser automation.
        Abre a página, dá play, verifica HD e captura stream.
        """
        started_at = datetime.now()
        evidence = DownloadEvidence(task_id=task.id, url=task.url)

        try:
            # Inicializar browser se necessário
            if self.browser is None:
                await self.initialize()

            # Criar contexto e página
            context = await self.browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            page = await context.new_page()

            # Coletar logs
            page.on("console", lambda msg: evidence.console_logs.append(str(msg)))

            # Navegar
            logger.info(f"Navigating to: {task.url}")
            response = await page.goto(str(task.url), wait_until="networkidle", timeout=task.timeout_seconds * 1000)

            if response.status != 200:
                raise Exception(f"HTTP {response.status}")

            # Capturar título
            evidence.page_title = await page.title()

            # Aguardar vídeo carregar
            await asyncio.sleep(2)

            # Checar por DRM
            drm_indicators = [
                "drm", "encrypted", "protected-content",
                "widevine", "fairplay", "playready"
            ]

            page_content = await page.content()
            evidence.drm_detected = any(indicator in page_content.lower() for indicator in drm_indicators)

            if evidence.drm_detected:
                logger.warning(f"DRM detected, aborting: {task.url}")
                await context.close()

                return DownloadResult(
                    task_id=task.id,
                    success=False,
                    status=DownloadStatus.ABORTED,
                    failure_reason=FailureReason.DRM_PROTECTED,
                    download_method=DownloadMethod.BROWSER_CAPTURE,
                    evidence=evidence.model_dump(),
                    started_at=started_at
                )

            # Localizar elemento de vídeo
            video_element = await page.query_selector("video")
            evidence.video_element_found = video_element is not None

            if not video_element:
                raise Exception("Video element not found")

            # Dar play
            await video_element.evaluate("el => el.play()")
            await asyncio.sleep(2)

            # Verificar qualidade (HD real?)
            video_width = await video_element.evaluate("el => el.videoWidth")
            video_height = await video_element.evaluate("el => el.videoHeight")

            logger.info(f"Video resolution: {video_width}x{video_height}")

            evidence.hd_verified = video_width >= 1280 and video_height >= 720

            if task.require_hd and not evidence.hd_verified:
                await context.close()

                return DownloadResult(
                    task_id=task.id,
                    success=False,
                    status=DownloadStatus.FAILED,
                    failure_reason=FailureReason.QUALITY_TOO_LOW,
                    error_message=f"Resolution {video_width}x{video_height} < 720p",
                    download_method=DownloadMethod.BROWSER_CAPTURE,
                    evidence=evidence.model_dump(),
                    started_at=started_at
                )

            # Screenshot como evidência
            screenshot_path = self.download_path / f"{task.id}_screenshot.png"
            await page.screenshot(path=str(screenshot_path))
            evidence.screenshots.append(str(screenshot_path))

            # AQUI: Captura do stream real
            # Placeholder — implementação real precisaria interceptar network requests
            # e baixar os chunks de vídeo (HLS/DASH)

            # Por enquanto, usar yt-dlp como fallback
            await context.close()

            logger.info("Browser verification OK, falling back to yt-dlp for actual download")
            return await self._ytdlp_fallback(task)

        except Exception as e:
            logger.error(f"Browser capture error: {e}")

            return DownloadResult(
                task_id=task.id,
                success=False,
                status=DownloadStatus.FAILED,
                failure_reason=FailureReason.UNKNOWN,
                error_message=str(e),
                download_method=DownloadMethod.BROWSER_CAPTURE,
                evidence=evidence.model_dump(),
                started_at=started_at
            )

    async def _ytdlp_fallback(self, task: DownloadTask) -> DownloadResult:
        """
        Fallback: usa yt-dlp para download direto.
        """
        started_at = datetime.now()

        try:
            import subprocess

            output_template = str(self.download_path / f"{task.id}.%(ext)s")

            # Comando yt-dlp
            cmd = [
                "yt-dlp",
                "--format", "bestvideo[height>=720]+bestaudio/best[height>=720]" if task.require_hd else "best",
                "--merge-output-format", "mp4",
                "--output", output_template,
                "--no-playlist",
                "--quiet",
                "--no-warnings",
                str(task.url)
            ]

            logger.info(f"Running yt-dlp: {' '.join(cmd)}")

            # Executar
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=task.timeout_seconds
            )

            if process.returncode == 0:
                # Encontrar arquivo baixado
                output_file = None
                for ext in ["mp4", "mkv", "webm"]:
                    candidate = self.download_path / f"{task.id}.{ext}"
                    if candidate.exists():
                        output_file = candidate
                        break

                if output_file:
                    file_size_mb = output_file.stat().st_size / (1024 * 1024)

                    return DownloadResult(
                        task_id=task.id,
                        success=True,
                        status=DownloadStatus.COMPLETED,
                        output_path=output_file,
                        file_size_mb=file_size_mb,
                        duration_seconds=task.metadata.duration_seconds,
                        actual_quality="hd" if task.require_hd else "unknown",
                        download_method=DownloadMethod.YTDLP,
                        started_at=started_at
                    )

            # Falha
            error_msg = stderr.decode() if stderr else "Unknown error"

            return DownloadResult(
                task_id=task.id,
                success=False,
                status=DownloadStatus.FAILED,
                failure_reason=FailureReason.UNKNOWN,
                error_message=error_msg,
                download_method=DownloadMethod.YTDLP,
                started_at=started_at
            )

        except asyncio.TimeoutError:
            return DownloadResult(
                task_id=task.id,
                success=False,
                status=DownloadStatus.FAILED,
                failure_reason=FailureReason.TIMEOUT,
                error_message="Download timeout",
                download_method=DownloadMethod.YTDLP,
                started_at=started_at
            )

        except Exception as e:
            return DownloadResult(
                task_id=task.id,
                success=False,
                status=DownloadStatus.FAILED,
                failure_reason=FailureReason.UNKNOWN,
                error_message=str(e),
                download_method=DownloadMethod.YTDLP,
                started_at=started_at
            )

    async def process_queue(self, max_concurrent: int = 2):
        """
        Processa fila de downloads.
        """
        logger.info(f"Processing download queue: {len(self.pending_tasks)} tasks")

        # Processar em batches
        while self.pending_tasks:
            # Pegar próximo batch
            batch = self.pending_tasks[:max_concurrent]
            self.pending_tasks = self.pending_tasks[max_concurrent:]

            # Executar em paralelo
            tasks = [self.download(task) for task in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Download task failed with exception: {result}")

        logger.info(f"Queue processed: {len(self.completed_tasks)} completed")

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do downloader"""

        total = len(self.completed_tasks)
        successful = sum(1 for r in self.completed_tasks if r.success)
        failed = total - successful

        return {
            "pending": len(self.pending_tasks),
            "active": len(self.active_tasks),
            "completed": total,
            "successful": successful,
            "failed": failed,
            "success_rate": successful / total if total > 0 else 0
        }
