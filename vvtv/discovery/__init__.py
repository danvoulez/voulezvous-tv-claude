"""
Discovery — Catalogação de conteúdo sem baixar
Pesquisa vídeos/músicas e salva apenas metadados (link, título, duração, tags, etc.)
"""

from .engine import DiscoveryEngine
from .sources import YouTubeSource, VimeoSource, SoundCloudSource
from .catalog import ContentCatalog

__all__ = ["DiscoveryEngine", "YouTubeSource", "VimeoSource", "SoundCloudSource", "ContentCatalog"]
