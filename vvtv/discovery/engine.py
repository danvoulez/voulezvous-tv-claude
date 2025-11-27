"""
Discovery Engine — Orquestra descoberta de conteúdo
Pesquisa continuamente e popula o catálogo
"""

import time
from typing import List, Dict, Any
from datetime import datetime, timedelta
from loguru import logger

from .models import DiscoveryQuery, ContentType, ContentMetadata
from .catalog import ContentCatalog
from .sources import ContentSource, create_source


class DiscoveryEngine:
    """
    Motor de descoberta de conteúdo.
    Pesquisa continuamente em diferentes fontes e popula o catálogo.
    """

    def __init__(
        self,
        catalog: ContentCatalog,
        sources: List[str] = None,
        owner_card: Dict[str, Any] = None
    ):
        self.catalog = catalog
        self.owner_card = owner_card or {}

        # Inicializar sources
        default_sources = ["youtube", "vimeo", "soundcloud"]
        source_names = sources or default_sources

        self.sources: List[ContentSource] = []
        for name in source_names:
            source = create_source(name)
            if source:
                self.sources.append(source)
                logger.info(f"Initialized source: {name}")

        self.running = False
        self.stats = {
            "discoveries_total": 0,
            "discoveries_today": 0,
            "last_discovery": None,
            "queries_executed": 0
        }

    def start(self):
        """Inicia motor de descoberta (roda em loop)"""
        self.running = True
        logger.info("Discovery engine started")

        while self.running:
            try:
                self._discovery_cycle()
                time.sleep(300)  # 5 minutos entre ciclos

            except KeyboardInterrupt:
                logger.info("Discovery engine stopping...")
                self.running = False
                break

            except Exception as e:
                logger.error(f"Discovery cycle error: {e}")
                time.sleep(60)  # Espera 1 min em caso de erro

    def stop(self):
        """Para motor de descoberta"""
        self.running = False
        logger.info("Discovery engine stopped")

    def _discovery_cycle(self):
        """Executa um ciclo de descoberta"""
        logger.info("Starting discovery cycle")

        # Obter queries baseadas no Cartão do Dono
        queries = self._generate_queries()

        discoveries_this_cycle = 0

        for query in queries:
            for source in self.sources:
                try:
                    # Executar busca
                    result = source.search(query)
                    self.stats["queries_executed"] += 1

                    # Adicionar ao catálogo
                    for item in result.items:
                        if self.catalog.add(item):
                            discoveries_this_cycle += 1
                            self.stats["discoveries_total"] += 1
                            self.stats["discoveries_today"] += 1
                            self.stats["last_discovery"] = datetime.now()

                    logger.info(
                        f"Source {source.name}: found {len(result.items)} items "
                        f"in {result.execution_time_ms}ms"
                    )

                except Exception as e:
                    logger.error(f"Error searching {source.name}: {e}")

                # Rate limiting
                time.sleep(2)

        logger.info(f"Discovery cycle complete: {discoveries_this_cycle} new items")

    def _generate_queries(self) -> List[DiscoveryQuery]:
        """
        Gera queries de busca baseadas no Cartão do Dono.
        """
        queries = []

        # Obter keywords do owner card
        content_config = self.owner_card.get("content", {})
        keywords_config = content_config.get("keywords", {})

        # Gerar queries para cada categoria
        for category, keywords in keywords_config.items():
            # Query para vídeos
            queries.append(DiscoveryQuery(
                keywords=keywords[:3],  # Top 3 keywords
                content_type=ContentType.VIDEO,
                require_hd=True,
                min_duration=300,  # 5 min
                max_results=20
            ))

            # Query para música (se categoria relevante)
            if category in ["music", "art"]:
                queries.append(DiscoveryQuery(
                    keywords=keywords[:3],
                    content_type=ContentType.MUSIC,
                    require_hd=False,
                    max_duration=600,  # 10 min
                    max_results=15
                ))

        # Temas principais
        primary_themes = content_config.get("primary_themes", [])
        for theme in primary_themes[:3]:  # Top 3 temas
            queries.append(DiscoveryQuery(
                keywords=[theme],
                require_hd=True,
                max_results=15
            ))

        logger.debug(f"Generated {len(queries)} discovery queries")
        return queries

    def discover_on_demand(self, keywords: List[str], content_type: Optional[ContentType] = None) -> int:
        """
        Descoberta sob demanda (fora do ciclo automático).
        Retorna número de itens descobertos.
        """
        query = DiscoveryQuery(
            keywords=keywords,
            content_type=content_type,
            require_hd=True,
            max_results=30
        )

        discoveries = 0

        for source in self.sources:
            try:
                result = source.search(query)

                for item in result.items:
                    if self.catalog.add(item):
                        discoveries += 1

            except Exception as e:
                logger.error(f"On-demand discovery error ({source.name}): {e}")

        logger.info(f"On-demand discovery: {discoveries} new items")
        return discoveries

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do motor"""
        return {
            **self.stats,
            "catalog_stats": self.catalog.get_stats(),
            "active_sources": [s.name for s in self.sources]
        }
