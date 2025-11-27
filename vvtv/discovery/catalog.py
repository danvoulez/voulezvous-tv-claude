"""
Catálogo de conteúdo descoberto (JSON-based storage)
"""

import json
import hashlib
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from filelock import FileLock
from loguru import logger

from .models import ContentMetadata, DiscoveryStatus, ContentType


class ContentCatalog:
    """
    Catálogo leve baseado em JSON para armazenar conteúdo descoberto.
    Thread-safe com file locking.
    """

    def __init__(self, storage_path: str = "./storage/catalog"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # Arquivos de catálogo por tipo
        self.video_catalog = self.storage_path / "videos.jsonl"
        self.music_catalog = self.storage_path / "music.jsonl"
        self.index_file = self.storage_path / "index.json"

        # Locks
        self.video_lock = FileLock(str(self.video_catalog) + ".lock")
        self.music_lock = FileLock(str(self.music_catalog) + ".lock")
        self.index_lock = FileLock(str(self.index_file) + ".lock")

        # Inicializar arquivos
        self._initialize()

    def _initialize(self):
        """Inicializa arquivos de catálogo"""
        for catalog_file in [self.video_catalog, self.music_catalog]:
            if not catalog_file.exists():
                catalog_file.touch()

        if not self.index_file.exists():
            with self.index_lock:
                self.index_file.write_text(json.dumps({
                    "total_videos": 0,
                    "total_music": 0,
                    "last_updated": datetime.now().isoformat()
                }))

    @staticmethod
    def _generate_id(url: str) -> str:
        """Gera ID único baseado na URL"""
        return hashlib.sha256(url.encode()).hexdigest()[:16]

    def _get_catalog_file(self, content_type: ContentType) -> tuple[Path, FileLock]:
        """Retorna arquivo de catálogo e lock apropriado"""
        if content_type == ContentType.MUSIC:
            return self.music_catalog, self.music_lock
        else:
            return self.video_catalog, self.video_lock

    def add(self, metadata: ContentMetadata) -> bool:
        """
        Adiciona conteúdo ao catálogo.
        Retorna True se foi adicionado, False se já existia.
        """
        catalog_file, lock = self._get_catalog_file(metadata.content_type)

        with lock:
            # Verificar se já existe
            if self.exists(metadata.id):
                logger.debug(f"Content {metadata.id} already in catalog")
                return False

            # Adicionar ao arquivo JSONL
            with catalog_file.open("a") as f:
                f.write(metadata.model_dump_json() + "\n")

            # Atualizar índice
            self._update_index(metadata.content_type, increment=1)

            logger.info(f"Added to catalog: {metadata.title} ({metadata.id})")
            return True

    def exists(self, content_id: str) -> bool:
        """Verifica se conteúdo existe no catálogo"""
        return self.get(content_id) is not None

    def get(self, content_id: str) -> Optional[ContentMetadata]:
        """Busca conteúdo por ID"""
        # Tentar nos dois catálogos
        for catalog_file, lock in [(self.video_catalog, self.video_lock),
                                    (self.music_catalog, self.music_lock)]:
            with lock:
                if not catalog_file.exists():
                    continue

                for line in catalog_file.read_text().splitlines():
                    if not line.strip():
                        continue

                    data = json.loads(line)
                    if data.get("id") == content_id:
                        return ContentMetadata(**data)

        return None

    def search(
        self,
        content_type: Optional[ContentType] = None,
        status: Optional[DiscoveryStatus] = None,
        themes: Optional[List[str]] = None,
        min_score: Optional[float] = None,
        limit: int = 100
    ) -> List[ContentMetadata]:
        """
        Busca conteúdo no catálogo com filtros.
        """
        results = []

        # Determinar catálogos a pesquisar
        catalogs = []
        if content_type == ContentType.MUSIC:
            catalogs = [(self.music_catalog, self.music_lock)]
        elif content_type in [ContentType.VIDEO, ContentType.SHORT]:
            catalogs = [(self.video_catalog, self.video_lock)]
        else:
            catalogs = [(self.video_catalog, self.video_lock),
                       (self.music_catalog, self.music_lock)]

        for catalog_file, lock in catalogs:
            with lock:
                if not catalog_file.exists():
                    continue

                for line in catalog_file.read_text().splitlines():
                    if not line.strip():
                        continue

                    data = json.loads(line)
                    metadata = ContentMetadata(**data)

                    # Aplicar filtros
                    if status and metadata.status != status:
                        continue

                    if themes:
                        if not any(theme in metadata.themes for theme in themes):
                            continue

                    if min_score is not None:
                        if metadata.discovery_score < min_score:
                            continue

                    results.append(metadata)

                    if len(results) >= limit:
                        return results

        # Ordenar por score e data
        results.sort(key=lambda x: (x.discovery_score, x.discovered_at), reverse=True)
        return results[:limit]

    def update_status(self, content_id: str, new_status: DiscoveryStatus) -> bool:
        """Atualiza status de um conteúdo"""
        metadata = self.get(content_id)
        if not metadata:
            return False

        # Atualizar
        metadata.status = new_status
        metadata.last_updated = datetime.now()

        # Remover antigo e adicionar atualizado
        self._remove(content_id)
        self.add(metadata)

        return True

    def _remove(self, content_id: str):
        """Remove conteúdo do catálogo (interno)"""
        for catalog_file, lock in [(self.video_catalog, self.video_lock),
                                    (self.music_catalog, self.music_lock)]:
            with lock:
                if not catalog_file.exists():
                    continue

                lines = catalog_file.read_text().splitlines()
                new_lines = []

                for line in lines:
                    if not line.strip():
                        continue

                    data = json.loads(line)
                    if data.get("id") != content_id:
                        new_lines.append(line)

                catalog_file.write_text("\n".join(new_lines) + "\n" if new_lines else "")

    def _update_index(self, content_type: ContentType, increment: int):
        """Atualiza índice de contagem"""
        with self.index_lock:
            index = json.loads(self.index_file.read_text())

            if content_type == ContentType.MUSIC:
                index["total_music"] = index.get("total_music", 0) + increment
            else:
                index["total_videos"] = index.get("total_videos", 0) + increment

            index["last_updated"] = datetime.now().isoformat()

            self.index_file.write_text(json.dumps(index, indent=2))

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do catálogo"""
        with self.index_lock:
            index = json.loads(self.index_file.read_text())

        # Contar por status
        status_counts = {}
        for status in DiscoveryStatus:
            count = len(self.search(status=status, limit=10000))
            status_counts[status.value] = count

        return {
            **index,
            "by_status": status_counts
        }

    def cleanup_old(self, days: int = 30) -> int:
        """
        Remove descobertas antigas não utilizadas.
        Retorna número de items removidos.
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        removed = 0

        for catalog_file, lock in [(self.video_catalog, self.video_lock),
                                    (self.music_catalog, self.music_lock)]:
            with lock:
                if not catalog_file.exists():
                    continue

                lines = catalog_file.read_text().splitlines()
                new_lines = []

                for line in lines:
                    if not line.strip():
                        continue

                    data = json.loads(line)
                    metadata = ContentMetadata(**data)

                    # Manter se:
                    # - Foi descoberto recentemente
                    # - Já foi agendado/baixado
                    # - Tem score alto
                    if (metadata.discovered_at > cutoff_date or
                        metadata.status in [DiscoveryStatus.SCHEDULED, DiscoveryStatus.DOWNLOADED] or
                        metadata.discovery_score > 0.8):
                        new_lines.append(line)
                    else:
                        removed += 1

                catalog_file.write_text("\n".join(new_lines) + "\n" if new_lines else "")

        logger.info(f"Cleaned up {removed} old discoveries")
        return removed
