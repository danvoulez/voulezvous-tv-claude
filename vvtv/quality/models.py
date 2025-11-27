"""
Modelos para Quality
"""

from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field


class QualityStatus(str, Enum):
    """Status de qualidade"""
    EXCELLENT = "excellent"  # Acima do esperado
    GOOD = "good"  # Dentro dos padrões
    ACCEPTABLE = "acceptable"  # Mínimo aceitável
    POOR = "poor"  # Abaixo do padrão
    FAILED = "failed"  # Falhou validação


class ProcessingAction(str, Enum):
    """Ações de processamento"""
    REMUX = "remux"  # Remux de container
    NORMALIZE_AUDIO = "normalize_audio"  # Normalizar áudio
    TRANSCODE = "transcode"  # Transcodificar
    CROP = "crop"  # Cortar bordas
    DEINTERLACE = "deinterlace"  # Desentrelaçar


class QualityReport(BaseModel):
    """Relatório de qualidade de um arquivo"""

    file_path: Path = Field(...)
    file_size_mb: float = Field(...)
    duration_seconds: float = Field(...)

    # Vídeo
    video_codec: Optional[str] = None
    video_resolution: Optional[str] = None  # "1920x1080"
    video_bitrate_mbps: Optional[float] = None
    video_fps: Optional[float] = None
    video_quality_score: float = Field(default=0.0, description="0-1")

    # Áudio
    audio_codec: Optional[str] = None
    audio_channels: Optional[int] = None
    audio_bitrate_kbps: Optional[float] = None
    audio_sample_rate: Optional[int] = None
    audio_loudness_lufs: Optional[float] = None  # LUFS
    audio_quality_score: float = Field(default=0.0, description="0-1")

    # Análise geral
    overall_quality: QualityStatus = Field(...)
    overall_score: float = Field(..., description="0-1")

    # Issues encontrados
    issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    # Processamento aplicado
    processing_applied: list[ProcessingAction] = Field(default_factory=list)

    # Metadata
    analyzed_at: datetime = Field(default_factory=datetime.now)
    processing_time_seconds: float = Field(default=0.0)


class QualityStandards(BaseModel):
    """Padrões de qualidade (do owner card)"""

    # Vídeo
    min_resolution_width: int = Field(default=1280)
    min_resolution_height: int = Field(default=720)
    min_video_bitrate_mbps: float = Field(default=2.5)
    acceptable_video_codecs: list[str] = Field(default=["h264", "h265", "vp9"])

    # Áudio
    min_audio_bitrate_kbps: int = Field(default=128)
    preferred_audio_bitrate_kbps: int = Field(default=256)
    target_loudness_lufs: float = Field(default=-16.0)
    loudness_tolerance_db: float = Field(default=2.0)
    acceptable_audio_codecs: list[str] = Field(default=["aac", "opus", "mp3"])
