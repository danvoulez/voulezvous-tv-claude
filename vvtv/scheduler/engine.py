"""
Scheduler Engine — Orquestra escolha T-4h
"""

import json
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from loguru import logger

from ..discovery.catalog import ContentCatalog
from ..discovery.models import ContentMetadata, DiscoveryStatus
from .models import (
    TimeSlot, SchedulingConstraints, ScheduledContent,
    Schedule, SchedulingDecision
)
from .strategy import SchedulingStrategy, BalancedStrategy, QualityFirstStrategy


class SchedulerEngine:
    """
    Motor de agendamento T-4h.
    Escolhe conteúdo 4 horas antes da janela livre.
    """

    def __init__(
        self,
        catalog: ContentCatalog,
        owner_card: Dict[str, Any],
        storage_path: str = "./storage/schedules"
    ):
        self.catalog = catalog
        self.owner_card = owner_card
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # Criar estratégias
        self.constraints = self._build_constraints()
        self.strategies = {
            "balanced": BalancedStrategy(self.constraints),
            "best_quality_first": QualityFirstStrategy(self.constraints),
            "diverse_experimental": BalancedStrategy(self.constraints)  # Por enquanto igual
        }

        # Histórico de conteúdo agendado (para evitar repetição)
        self.history: List[ContentMetadata] = []
        self._load_history()

    def _build_constraints(self) -> SchedulingConstraints:
        """Constrói constraints baseado no Cartão do Dono"""

        quotas = self.owner_card.get("quotas", {})
        repetition = self.owner_card.get("repetition", {})
        quality = self.owner_card.get("quality", {})

        return SchedulingConstraints(
            min_music_percentage=quotas.get("music_percentage", 25) / 100,
            max_music_percentage=(quotas.get("music_percentage", 25) + 10) / 100,
            min_hours_between_same_artist=quotas.get("min_hours_between_same_artist", 4),
            min_hours_between_same_theme=quotas.get("min_hours_between_same_theme", 2),
            max_same_category_in_row=quotas.get("max_same_category_in_row", 3),
            min_days_to_repeat_content=repetition.get("same_content", {}).get("min_days", 14),
            min_quality_score=0.6
        )

    def schedule_for_window(
        self,
        start_time: datetime,
        duration_minutes: int,
        window_type: str = "daytime"
    ) -> Schedule:
        """
        Agenda conteúdo para uma janela específica.
        Chamado T-4h antes da janela.
        """
        logger.info(f"Scheduling for window: {start_time} ({duration_minutes}min, {window_type})")

        # Criar time slot
        slot = TimeSlot(
            start_time=start_time,
            end_time=start_time + timedelta(minutes=duration_minutes),
            duration_minutes=duration_minutes,
            window_type=window_type
        )

        # Selecionar estratégia baseada no tipo de janela
        strategy_name = self._get_strategy_for_window(window_type)
        strategy = self.strategies.get(strategy_name, self.strategies["balanced"])

        logger.info(f"Using strategy: {strategy_name}")

        # Obter candidatos do catálogo
        candidates = self._get_candidates()

        logger.info(f"Found {len(candidates)} candidates")

        # Selecionar conteúdo
        selected = strategy.select_content(
            candidates=candidates,
            slot=slot,
            already_scheduled=[],
            history=self.history
        )

        # Criar scheduled content
        scheduled_content = []
        for i, content in enumerate(selected):
            # Calcular score
            score = strategy.score_content(content, slot, scheduled_content, self.history)

            scheduled_content.append(ScheduledContent(
                metadata=content,
                slot=slot,
                position=i,
                score=score,
                reasons=[f"strategy:{strategy_name}", f"score:{score:.3f}"]
            ))

            # Atualizar status no catálogo
            self.catalog.update_status(content.id, DiscoveryStatus.SCHEDULED)

        # Criar schedule
        schedule = Schedule(
            date=start_time.date(),
            slots=[slot],
            content=scheduled_content
        )
        schedule.calculate_stats()

        # Salvar
        self._save_schedule(schedule)

        # Adicionar ao histórico
        self.history.extend([sc.metadata for sc in scheduled_content])
        self._save_history()

        logger.info(
            f"Schedule created: {len(scheduled_content)} items, "
            f"{schedule.music_percentage*100:.1f}% music, "
            f"{schedule.coverage_percentage*100:.1f}% coverage"
        )

        return schedule

    def _get_strategy_for_window(self, window_type: str) -> str:
        """Retorna estratégia apropriada para tipo de janela"""

        schedule_config = self.owner_card.get("schedule", {})
        window_config = schedule_config.get(window_type, {})

        return window_config.get("strategy", "balanced")

    def _get_candidates(self) -> List[ContentMetadata]:
        """
        Obtém candidatos do catálogo.
        Filtra conteúdo já usado recentemente.
        """

        # IDs usados nos últimos N dias
        cutoff_date = datetime.now() - timedelta(days=self.constraints.min_days_to_repeat_content)
        used_ids = {
            h.id for h in self.history
            if h.discovered_at > cutoff_date
        }

        # Buscar candidatos validados
        all_candidates = self.catalog.search(
            status=DiscoveryStatus.DISCOVERED,
            min_score=self.constraints.min_quality_score,
            limit=500
        )

        # Filtrar já usados
        candidates = [c for c in all_candidates if c.id not in used_ids]

        return candidates

    def get_upcoming_slots(self, hours: int = 24) -> List[TimeSlot]:
        """
        Retorna próximas janelas de tempo nas próximas N horas.
        """
        slots = []
        current_time = datetime.now()
        end_time = current_time + timedelta(hours=hours)

        schedule_config = self.owner_card.get("schedule", {})

        # Para cada tipo de janela no config
        for window_type, config in schedule_config.items():
            if not isinstance(config, dict):
                continue

            # Parse horários
            start_str = config.get("start", "00:00")
            end_str = config.get("end", "23:59")

            # Criar slot para hoje e amanhã
            for day_offset in [0, 1]:
                base_date = (current_time + timedelta(days=day_offset)).date()

                start_hour, start_min = map(int, start_str.split(":"))
                end_hour, end_min = map(int, end_str.split(":"))

                slot_start = datetime.combine(base_date, datetime.min.time()) + \
                            timedelta(hours=start_hour, minutes=start_min)
                slot_end = datetime.combine(base_date, datetime.min.time()) + \
                          timedelta(hours=end_hour, minutes=end_min)

                # Ajustar se fim é no dia seguinte
                if slot_end < slot_start:
                    slot_end += timedelta(days=1)

                # Só incluir se estiver no range
                if slot_start >= current_time and slot_start <= end_time:
                    duration_minutes = int((slot_end - slot_start).total_seconds() / 60)

                    slots.append(TimeSlot(
                        start_time=slot_start,
                        end_time=slot_end,
                        duration_minutes=duration_minutes,
                        window_type=window_type
                    ))

        # Ordenar por tempo
        slots.sort(key=lambda s: s.start_time)
        return slots

    def schedule_t_minus_4h(self):
        """
        Verifica próximas janelas e agenda conteúdo para T-4h.
        Deve rodar a cada hora.
        """
        logger.info("Running T-4h scheduler check")

        # Obter janelas nas próximas 5 horas
        upcoming_slots = self.get_upcoming_slots(hours=5)

        for slot in upcoming_slots:
            # Verificar se está entre T-4h e T-3h
            time_until_slot = slot.start_time - datetime.now()
            hours_until = time_until_slot.total_seconds() / 3600

            if 3 <= hours_until <= 4:
                # Verificar se já foi agendado
                if not self._is_slot_scheduled(slot):
                    logger.info(f"Scheduling content for T-4h: {slot.start_time}")

                    self.schedule_for_window(
                        start_time=slot.start_time,
                        duration_minutes=slot.duration_minutes,
                        window_type=slot.window_type
                    )

    def _is_slot_scheduled(self, slot: TimeSlot) -> bool:
        """Verifica se janela já foi agendada"""

        schedule_file = self.storage_path / f"schedule_{slot.start_time.strftime('%Y%m%d_%H%M')}.json"
        return schedule_file.exists()

    def _save_schedule(self, schedule: Schedule):
        """Salva schedule em arquivo"""

        filename = f"schedule_{schedule.date.strftime('%Y%m%d')}.json"
        filepath = self.storage_path / filename

        with filepath.open("w") as f:
            f.write(schedule.model_dump_json(indent=2))

    def _load_history(self):
        """Carrega histórico de conteúdo agendado"""

        history_file = self.storage_path / "history.jsonl"
        if not history_file.exists():
            return

        with history_file.open("r") as f:
            for line in f:
                if line.strip():
                    data = json.loads(line)
                    self.history.append(ContentMetadata(**data))

        # Manter apenas últimos 30 dias
        cutoff = datetime.now() - timedelta(days=30)
        self.history = [h for h in self.history if h.discovered_at > cutoff]

    def _save_history(self):
        """Salva histórico"""

        history_file = self.storage_path / "history.jsonl"

        with history_file.open("w") as f:
            for item in self.history:
                f.write(item.model_dump_json() + "\n")
