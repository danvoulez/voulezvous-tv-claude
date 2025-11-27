"""
Downloader — Captura com navegador real
Baixa conteúdo via automação de navegador, garantindo HD real
"""

from .engine import DownloaderEngine
from .models import DownloadTask, DownloadResult

__all__ = ["DownloaderEngine", "DownloadTask", "DownloadResult"]
