"""
Streamer — Transmissão 24/7 via ffmpeg
"""

import subprocess
import threading
from pathlib import Path
from typing import Optional
from loguru import logger


class Streamer:
    """
    Transmite conteúdo 24/7 via ffmpeg.
    """

    def __init__(self, stream_url: str, stream_key: Optional[str] = None):
        self.stream_url = stream_url
        self.stream_key = stream_key

        self.process: Optional[subprocess.Popen] = None
        self.is_streaming = False

    def stream_file(self, file_path: Path):
        """
        Transmite um arquivo.
        """
        logger.info(f"Streaming: {file_path.name}")

        # Construir URL final
        target_url = self.stream_url
        if self.stream_key:
            target_url = f"{self.stream_url}/{self.stream_key}"

        # Comando ffmpeg
        cmd = [
            "ffmpeg",
            "-re",  # Ler em tempo real
            "-i", str(file_path),
            "-c:v", "copy",  # Copy video
            "-c:a", "aac",  # Reencode audio
            "-b:a", "192k",
            "-f", "flv",  # FLV para RTMP
            target_url
        ]

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            self.is_streaming = True

            # Aguardar fim
            self.process.wait()
            self.is_streaming = False

            logger.info(f"Streaming complete: {file_path.name}")

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            self.is_streaming = False

    def stop(self):
        """Para transmissão"""

        if self.process:
            self.process.terminate()
            self.process.wait(timeout=5)
            self.is_streaming = False
            logger.info("Streaming stopped")
