"""
Modelos para Curator
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field


class IssueType(str, Enum):
    """Tipos de problemas identificados"""
    REPETITION = "repetition"  # Repetição excessiva
    LACK_OF_MUSIC = "lack_of_music"  # Falta de música
    MONOTONOUS = "monotonous"  # Sequência cansativa
    QUALITY_ISSUE = "quality_issue"  # Qualidade abaixo do padrão
    IMBALANCE = "imbalance"  # Desbalanceamento de temas


class ActionType(str, Enum):
    """Tipos de ação do curador"""
    SUGGEST = "suggest"  # Apenas sugerir
    REORDER = "reorder"  # Reordenar items
    SWAP = "swap"  # Trocar items específicos
    INJECT = "inject"  # Injetar novo conteúdo
    SKIP = "skip"  # Pular conteúdo


class CuratorSuggestion(BaseModel):
    """Sugestão do curador"""

    issue_type: IssueType = Field(..., description="Tipo de problema")
    severity: float = Field(..., description="Severidade (0-1)")
    description: str = Field(..., description="Descrição do problema")
    suggested_action: ActionType = Field(..., description="Ação sugerida")
    reasoning: str = Field(..., description="Raciocínio")
    confidence: float = Field(..., description="Confiança (0-1)")
    timestamp: datetime = Field(default_factory=datetime.now)

    # Detalhes da ação sugerida
    action_details: Dict[str, Any] = Field(default_factory=dict)


class CuratorDecision(BaseModel):
    """Decisão tomada pelo curador"""

    suggestion: CuratorSuggestion = Field(..., description="Sugestão original")
    action_taken: ActionType = Field(..., description="Ação efetivamente tomada")
    executed: bool = Field(..., description="Foi executada?")
    auto_executed: bool = Field(..., description="Foi automática?")
    reasoning: str = Field(..., description="Raciocínio da decisão")
    timestamp: datetime = Field(default_factory=datetime.now)

    # Resultados
    items_affected: int = Field(default=0)
    success: bool = Field(default=True)
    error_message: Optional[str] = None


class CuratorLimits(BaseModel):
    """Limites de segurança do curador"""

    max_changes_per_hour: int = Field(default=5, description="Máximo de mudanças por hora")
    min_confidence_to_act: float = Field(default=0.75, description="Confiança mínima para agir")
    max_reorder_percentage: float = Field(default=0.20, description="% máxima de reordenação")

    # Counters (runtime)
    changes_this_hour: int = Field(default=0)
    last_reset: datetime = Field(default_factory=datetime.now)


class CuratorAnalysis(BaseModel):
    """Análise completa do curador"""

    schedule_id: str = Field(..., description="ID da grade analisada")
    timestamp: datetime = Field(default_factory=datetime.now)

    # Issues identificados
    issues: List[CuratorSuggestion] = Field(default_factory=list)

    # Estatísticas
    total_items: int = Field(...)
    music_percentage: float = Field(...)
    variety_score: float = Field(..., description="Score de variedade (0-1)")
    quality_score: float = Field(..., description="Score médio de qualidade (0-1)")

    # Recomendações
    overall_health: float = Field(..., description="Saúde geral (0-1)")
    recommended_actions: List[CuratorSuggestion] = Field(default_factory=list)
