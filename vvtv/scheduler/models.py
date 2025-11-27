"""
Modelos para Scheduler
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

from ..discovery.models import ContentMetadata


class TimeSlot(BaseModel):
    """Janela de tempo para programação"""

    start_time: datetime = Field(..., description="Início da janela")
    end_time: datetime = Field(..., description="Fim da janela")
    duration_minutes: int = Field(..., description="Duração em minutos")
    window_type: str = Field(..., description="Tipo de janela (prime_time, daytime, late_night)")

    @property
    def duration_seconds(self) -> int:
        return self.duration_minutes * 60


class SchedulingConstraints(BaseModel):
    """Restrições de agendamento"""

    # Quotas
    min_music_percentage: float = Field(default=0.20, description="Mínimo % de música")
    max_music_percentage: float = Field(default=0.30, description="Máximo % de música")

    # Diversidade
    min_hours_between_same_artist: int = Field(default=4)
    min_hours_between_same_theme: int = Field(default=2)
    max_same_category_in_row: int = Field(default=3)

    # Repetição
    min_days_to_repeat_content: int = Field(default=14)

    # Qualidade
    min_quality_score: float = Field(default=0.6, description="Score mínimo (0-1)")


class ScheduledContent(BaseModel):
    """Conteúdo agendado"""

    metadata: ContentMetadata = Field(..., description="Metadados do conteúdo")
    slot: TimeSlot = Field(..., description="Janela agendada")
    position: int = Field(..., description="Posição na grade")
    scheduled_at: datetime = Field(default_factory=datetime.now, description="Quando foi agendado")
    score: float = Field(..., description="Score de agendamento")
    reasons: List[str] = Field(default_factory=list, description="Razões da escolha")


class Schedule(BaseModel):
    """Grade de programação"""

    date: datetime = Field(..., description="Data da grade")
    slots: List[TimeSlot] = Field(..., description="Janelas de tempo")
    content: List[ScheduledContent] = Field(..., description="Conteúdo agendado")

    total_duration_seconds: int = Field(default=0)
    music_percentage: float = Field(default=0.0)
    coverage_percentage: float = Field(default=0.0)

    created_at: datetime = Field(default_factory=datetime.now)

    def calculate_stats(self):
        """Calcula estatísticas da grade"""
        if not self.content:
            return

        total_duration = sum(c.metadata.duration_seconds for c in self.content)
        music_duration = sum(
            c.metadata.duration_seconds for c in self.content
            if c.metadata.content_type.value == "music"
        )

        self.total_duration_seconds = total_duration
        self.music_percentage = music_duration / total_duration if total_duration > 0 else 0

        # Coverage: quanto da janela foi preenchido
        total_slot_duration = sum(s.duration_seconds for s in self.slots)
        self.coverage_percentage = total_duration / total_slot_duration if total_slot_duration > 0 else 0


class SchedulingDecision(BaseModel):
    """Decisão de agendamento"""

    content_id: str = Field(..., description="ID do conteúdo")
    selected: bool = Field(..., description="Foi selecionado?")
    score: float = Field(..., description="Score final")
    reasoning: Dict[str, Any] = Field(..., description="Raciocínio da decisão")
    timestamp: datetime = Field(default_factory=datetime.now)
