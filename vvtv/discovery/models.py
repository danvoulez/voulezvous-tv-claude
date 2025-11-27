"""
Modelos de dados para Discovery
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, HttpUrl


class ContentType(str, Enum):
    """Tipo de conteúdo"""
    VIDEO = "video"
    MUSIC = "music"
    SHORT = "short"  # Vídeo curto (< 5min)


class Quality(str, Enum):
    """Qualidade estimada"""
    SD = "sd"  # < 720p
    HD = "hd"  # 720p
    FULL_HD = "full_hd"  # 1080p
    UHD = "uhd"  # 4K+
    UNKNOWN = "unknown"


class DiscoveryStatus(str, Enum):
    """Status da descoberta"""
    DISCOVERED = "discovered"  # Apenas catalogado
    VALIDATED = "validated"  # Metadados validados
    SCHEDULED = "scheduled"  # Agendado para T-4h
    DOWNLOADED = "downloaded"  # Já baixado
    FAILED = "failed"  # Falhou ao baixar
    REJECTED = "rejected"  # Rejeitado pelo curador


class ContentMetadata(BaseModel):
    """Metadados de conteúdo (sem baixar)"""

    # Identificação
    id: str = Field(..., description="ID único (hash do URL)")
    source: str = Field(..., description="Fonte (youtube, vimeo, etc.)")
    url: HttpUrl = Field(..., description="URL do conteúdo")

    # Informações básicas
    title: str = Field(..., description="Título")
    description: Optional[str] = Field(None, description="Descrição")
    content_type: ContentType = Field(..., description="Tipo de conteúdo")

    # Metadados técnicos
    duration_seconds: int = Field(..., description="Duração em segundos")
    estimated_quality: Quality = Field(default=Quality.UNKNOWN, description="Qualidade estimada")
    has_hd: bool = Field(default=False, description="Tem versão HD disponível")
    has_drm: Optional[bool] = Field(None, description="Tem DRM (se conhecido)")

    # Categorização
    tags: List[str] = Field(default_factory=list, description="Tags/palavras-chave")
    themes: List[str] = Field(default_factory=list, description="Temas identificados")
    artist: Optional[str] = Field(None, description="Artista (se música)")
    category: Optional[str] = Field(None, description="Categoria principal")

    # Métricas de popularidade
    view_count: Optional[int] = Field(None, description="Número de visualizações")
    like_count: Optional[int] = Field(None, description="Número de likes")
    publish_date: Optional[datetime] = Field(None, description="Data de publicação")

    # Controle interno
    discovered_at: datetime = Field(default_factory=datetime.now, description="Quando foi descoberto")
    status: DiscoveryStatus = Field(default=DiscoveryStatus.DISCOVERED, description="Status atual")
    last_updated: datetime = Field(default_factory=datetime.now, description="Última atualização")

    # Score e prioridade
    discovery_score: float = Field(default=0.0, description="Score de relevância (0-1)")
    priority: int = Field(default=50, description="Prioridade (0-100)")

    # Evidências
    evidence: Dict[str, Any] = Field(default_factory=dict, description="Evidências de descoberta")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "abc123def456",
                "source": "youtube",
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "title": "Amazing Space Documentary",
                "content_type": "video",
                "duration_seconds": 3600,
                "estimated_quality": "hd",
                "has_hd": True,
                "tags": ["space", "documentary", "science"],
                "themes": ["astronomy", "physics"],
                "discovery_score": 0.85
            }
        }


class DiscoveryQuery(BaseModel):
    """Query para descoberta de conteúdo"""

    keywords: List[str] = Field(..., description="Palavras-chave")
    content_type: Optional[ContentType] = Field(None, description="Tipo de conteúdo")
    min_duration: Optional[int] = Field(None, description="Duração mínima (segundos)")
    max_duration: Optional[int] = Field(None, description="Duração máxima (segundos)")
    require_hd: bool = Field(default=True, description="Requer HD")
    max_results: int = Field(default=50, description="Máximo de resultados")
    published_after: Optional[datetime] = Field(None, description="Publicado depois de")


class DiscoveryResult(BaseModel):
    """Resultado de uma operação de descoberta"""

    query: DiscoveryQuery = Field(..., description="Query executada")
    items: List[ContentMetadata] = Field(..., description="Items descobertos")
    total_found: int = Field(..., description="Total encontrado")
    timestamp: datetime = Field(default_factory=datetime.now, description="Timestamp")
    source: str = Field(..., description="Fonte consultada")
    execution_time_ms: int = Field(..., description="Tempo de execução (ms)")
