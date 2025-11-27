"""
Modelos para Downloader
"""

from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from pathlib import Path
from pydantic import BaseModel, Field, HttpUrl

from ..discovery.models import ContentMetadata


class DownloadStatus(str, Enum):
    """Status do download"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    VERIFYING = "verifying"  # Verificando qualidade
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED = "aborted"  # Abortado (DRM, etc.)


class DownloadMethod(str, Enum):
    """Método de download"""
    BROWSER_CAPTURE = "browser_capture"  # Captura via navegador
    YTDLP = "ytdlp"  # yt-dlp direto (fallback)
    STREAM_CAPTURE = "stream_capture"  # Captura de stream


class FailureReason(str, Enum):
    """Razões de falha"""
    DRM_PROTECTED = "drm_protected"
    NOT_AVAILABLE = "not_available"
    QUALITY_TOO_LOW = "quality_too_low"
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    UNKNOWN = "unknown"


class DownloadTask(BaseModel):
    """Tarefa de download"""

    id: str = Field(..., description="ID da tarefa")
    metadata: ContentMetadata = Field(..., description="Metadados do conteúdo")
    url: HttpUrl = Field(..., description="URL para download")

    # Configurações
    require_hd: bool = Field(default=True, description="Requer HD")
    max_attempts: int = Field(default=3, description="Máximo de tentativas")
    timeout_seconds: int = Field(default=300, description="Timeout em segundos")

    # Estado
    status: DownloadStatus = Field(default=DownloadStatus.PENDING)
    attempts: int = Field(default=0)
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Resultados
    output_path: Optional[str] = None
    actual_quality: Optional[str] = None
    file_size_mb: Optional[float] = None
    download_method: Optional[DownloadMethod] = None


class DownloadResult(BaseModel):
    """Resultado de um download"""

    task_id: str = Field(..., description="ID da tarefa")
    success: bool = Field(..., description="Sucesso?")
    status: DownloadStatus = Field(..., description="Status final")

    # Se sucesso
    output_path: Optional[Path] = None
    file_size_mb: Optional[float] = None
    duration_seconds: Optional[int] = None
    actual_quality: Optional[str] = None
    download_method: DownloadMethod = Field(...)

    # Se falha
    failure_reason: Optional[FailureReason] = None
    error_message: Optional[str] = None

    # Evidências
    evidence: Dict[str, Any] = Field(default_factory=dict, description="Evidências de captura")

    # Timing
    started_at: datetime = Field(...)
    completed_at: datetime = Field(default_factory=datetime.now)

    @property
    def elapsed_seconds(self) -> float:
        return (self.completed_at - self.started_at).total_seconds()


class DownloadEvidence(BaseModel):
    """Evidências de download (para auditoria)"""

    task_id: str = Field(...)
    url: str = Field(...)
    timestamp: datetime = Field(default_factory=datetime.now)

    # Informações capturadas
    page_title: Optional[str] = None
    video_element_found: bool = Field(default=False)
    network_requests: int = Field(default=0)
    hd_verified: bool = Field(default=False)
    drm_detected: bool = Field(default=False)

    # Screenshots (paths)
    screenshots: list[str] = Field(default_factory=list)

    # Logs
    console_logs: list[str] = Field(default_factory=list)
    network_logs: list[str] = Field(default_factory=list)
