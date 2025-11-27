"""
Estratégias de agendamento
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from datetime import datetime, timedelta
from loguru import logger

from ..discovery.models import ContentMetadata, ContentType
from .models import TimeSlot, SchedulingConstraints, ScheduledContent


class SchedulingStrategy(ABC):
    """Interface base para estratégias de agendamento"""

    def __init__(self, constraints: SchedulingConstraints):
        self.constraints = constraints

    @abstractmethod
    def score_content(
        self,
        content: ContentMetadata,
        slot: TimeSlot,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> float:
        """
        Calcula score para um conteúdo em uma janela.
        Retorna: 0.0 a 1.0 (maior = melhor)
        """
        pass

    @abstractmethod
    def select_content(
        self,
        candidates: List[ContentMetadata],
        slot: TimeSlot,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> List[ContentMetadata]:
        """
        Seleciona conteúdo para preencher uma janela.
        """
        pass


class BalancedStrategy(SchedulingStrategy):
    """
    Estratégia balanceada: equilibra qualidade, variedade e quotas
    """

    def score_content(
        self,
        content: ContentMetadata,
        slot: TimeSlot,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> float:
        """Score baseado em múltiplos fatores"""

        scores = {}

        # 1. Score de qualidade (30%)
        scores["quality"] = content.discovery_score * 0.3

        # 2. Score de popularidade (20%)
        if content.view_count:
            # Normalizar view count (assumindo escala log)
            import math
            popularity = min(1.0, math.log10(content.view_count + 1) / 7)  # log10(10M) ≈ 7
            scores["popularity"] = popularity * 0.2
        else:
            scores["popularity"] = 0.1

        # 3. Score de novidade (20%)
        # Preferir conteúdo mais recente
        if content.publish_date:
            days_old = (datetime.now() - content.publish_date).days
            freshness = max(0, 1 - (days_old / 365))  # Decai ao longo de 1 ano
            scores["freshness"] = freshness * 0.2
        else:
            scores["freshness"] = 0.1

        # 4. Score de variedade (30%)
        variety_score = self._calculate_variety_score(content, already_scheduled, history)
        scores["variety"] = variety_score * 0.3

        # Score final
        total_score = sum(scores.values())

        logger.debug(f"Scored '{content.title}': {total_score:.3f} {scores}")
        return total_score

    def _calculate_variety_score(
        self,
        content: ContentMetadata,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> float:
        """Calcula score de variedade (evita repetição)"""

        penalties = []

        # Penalizar se artista recente
        if content.artist:
            recent_same_artist = [
                s for s in already_scheduled
                if s.metadata.artist == content.artist
            ]
            if recent_same_artist:
                penalties.append(0.5)  # -50% se já tem do mesmo artista

        # Penalizar temas repetidos
        recent_themes = set()
        for scheduled in already_scheduled[-5:]:  # Últimos 5
            recent_themes.update(scheduled.metadata.themes)

        common_themes = set(content.themes) & recent_themes
        if common_themes:
            theme_penalty = len(common_themes) * 0.2
            penalties.append(min(0.6, theme_penalty))

        # Penalizar se tipo está sobre-representado
        scheduled_types = [s.metadata.content_type for s in already_scheduled[-10:]]
        same_type_count = scheduled_types.count(content.content_type)
        if same_type_count >= self.constraints.max_same_category_in_row:
            penalties.append(0.7)  # Forte penalidade

        # Score final de variedade
        if penalties:
            avg_penalty = sum(penalties) / len(penalties)
            return max(0, 1.0 - avg_penalty)

        return 1.0

    def select_content(
        self,
        candidates: List[ContentMetadata],
        slot: TimeSlot,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> List[ContentMetadata]:
        """
        Seleciona conteúdo para preencher uma janela usando estratégia balanceada.
        """
        selected = []
        remaining_time = slot.duration_seconds
        used_ids = {s.metadata.id for s in already_scheduled}

        # Calcular quota de música para esta janela
        target_music_seconds = remaining_time * self.constraints.min_music_percentage
        current_music_seconds = 0

        # Ordernar candidatos por score
        scored_candidates = [
            (content, self.score_content(content, slot, already_scheduled, history))
            for content in candidates
            if content.id not in used_ids
        ]
        scored_candidates.sort(key=lambda x: x[1], reverse=True)

        # Selecionar conteúdo
        for content, score in scored_candidates:
            # Parar se não cabe
            if content.duration_seconds > remaining_time:
                continue

            # Garantir quota de música
            is_music = content.content_type == ContentType.MUSIC
            if current_music_seconds < target_music_seconds and not is_music:
                continue  # Precisa priorizar música

            # Selecionar
            selected.append(content)
            used_ids.add(content.id)
            remaining_time -= content.duration_seconds

            if is_music:
                current_music_seconds += content.duration_seconds

            # Parar se janela está cheia
            if remaining_time < 60:  # Menos de 1 minuto
                break

        logger.info(
            f"Selected {len(selected)} items for slot "
            f"(music: {current_music_seconds/60:.1f}min / {target_music_seconds/60:.1f}min target)"
        )

        return selected


class QualityFirstStrategy(SchedulingStrategy):
    """
    Estratégia: qualidade em primeiro lugar
    Usada no horário nobre
    """

    def score_content(
        self,
        content: ContentMetadata,
        slot: TimeSlot,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> float:
        """Score focado em qualidade"""

        # Principalmente discovery score
        quality_score = content.discovery_score * 0.6

        # Popularidade
        if content.view_count:
            import math
            popularity = min(1.0, math.log10(content.view_count + 1) / 7)
            quality_score += popularity * 0.3
        else:
            quality_score += 0.1

        # Pequeno bônus para variedade
        variety = self._simple_variety_check(content, already_scheduled)
        quality_score += variety * 0.1

        return quality_score

    def _simple_variety_check(
        self,
        content: ContentMetadata,
        already_scheduled: List[ScheduledContent]
    ) -> float:
        """Checagem simples de variedade"""

        # Penalizar se artista/tema recente
        recent_artists = {s.metadata.artist for s in already_scheduled[-3:]}
        if content.artist in recent_artists:
            return 0.3

        return 1.0

    def select_content(
        self,
        candidates: List[ContentMetadata],
        slot: TimeSlot,
        already_scheduled: List[ScheduledContent],
        history: List[ContentMetadata]
    ) -> List[ContentMetadata]:
        """Seleciona conteúdo priorizando qualidade"""

        # Similar ao balanced, mas com score de qualidade
        selected = []
        remaining_time = slot.duration_seconds
        used_ids = {s.metadata.id for s in already_scheduled}

        scored_candidates = [
            (content, self.score_content(content, slot, already_scheduled, history))
            for content in candidates
            if content.id not in used_ids and content.discovery_score >= 0.7  # Só alta qualidade
        ]
        scored_candidates.sort(key=lambda x: x[1], reverse=True)

        for content, score in scored_candidates:
            if content.duration_seconds > remaining_time:
                continue

            selected.append(content)
            used_ids.add(content.id)
            remaining_time -= content.duration_seconds

            if remaining_time < 60:
                break

        return selected
