"""
Curator Engine — IA Vigilante
Usa Claude para analisar schedules e sugerir/fazer ajustes
"""

import os
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from loguru import logger
from anthropic import Anthropic

from ..scheduler.models import Schedule, ScheduledContent
from .models import (
    CuratorSuggestion, CuratorDecision, CuratorLimits,
    CuratorAnalysis, IssueType, ActionType
)


class CuratorEngine:
    """
    Curador inteligente que revisa schedules antes do download.
    Usa Claude para análise e decisões.
    """

    def __init__(
        self,
        owner_card: Dict[str, Any],
        api_key: Optional[str] = None
    ):
        self.owner_card = owner_card
        self.curator_config = owner_card.get("curator", {})

        # Configurar limites
        limits_config = self.curator_config.get("limits", {})
        self.limits = CuratorLimits(
            max_changes_per_hour=limits_config.get("max_changes_per_hour", 5),
            min_confidence_to_act=limits_config.get("min_confidence_to_act", 0.75),
            max_reorder_percentage=limits_config.get("max_reorder_percentage", 0.20)
        )

        # Cliente Anthropic
        api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if api_key:
            self.client = Anthropic(api_key=api_key)
            self.enabled = self.curator_config.get("enabled", True)
        else:
            logger.warning("Anthropic API key not found - Curator disabled")
            self.client = None
            self.enabled = False

        # Histórico de decisões
        self.decision_history: List[CuratorDecision] = []

    def analyze_schedule(self, schedule: Schedule) -> CuratorAnalysis:
        """
        Analisa uma grade e identifica potenciais problemas.
        """
        logger.info(f"Analyzing schedule: {schedule.date}")

        # Coletar estatísticas
        stats = self._calculate_statistics(schedule)

        # Identificar issues
        issues = self._identify_issues(schedule, stats)

        # Filtrar por severidade e criar recomendações
        recommended_actions = [
            issue for issue in issues
            if issue.severity >= 0.5  # Severidade mínima
        ]
        recommended_actions.sort(key=lambda x: x.severity, reverse=True)

        # Calcular saúde geral
        overall_health = self._calculate_health(stats, issues)

        analysis = CuratorAnalysis(
            schedule_id=f"schedule_{schedule.date}",
            total_items=len(schedule.content),
            music_percentage=stats["music_percentage"],
            variety_score=stats["variety_score"],
            quality_score=stats["quality_score"],
            issues=issues,
            recommended_actions=recommended_actions,
            overall_health=overall_health
        )

        logger.info(
            f"Analysis complete: {len(issues)} issues, "
            f"health={overall_health:.2f}, quality={stats['quality_score']:.2f}"
        )

        return analysis

    def review_and_adjust(self, schedule: Schedule) -> tuple[Schedule, List[CuratorDecision]]:
        """
        Revisa schedule e faz ajustes se necessário.
        Retorna schedule (possivelmente modificado) e decisões tomadas.
        """
        if not self.enabled:
            logger.info("Curator disabled - skipping review")
            return schedule, []

        # Reset counter se passou 1 hora
        self._reset_limits_if_needed()

        # Verificar se pode fazer mudanças
        if self.limits.changes_this_hour >= self.limits.max_changes_per_hour:
            logger.warning("Curator hit hourly limit - only suggesting")

        # Analisar
        analysis = self.analyze_schedule(schedule)

        # Processar recomendações
        decisions = []
        modified_schedule = schedule

        for suggestion in analysis.recommended_actions:
            # Decidir se executar ou apenas sugerir
            decision = self._make_decision(suggestion, modified_schedule)
            decisions.append(decision)

            # Executar se apropriado
            if decision.executed and decision.success:
                modified_schedule = self._apply_decision(modified_schedule, decision)
                self.limits.changes_this_hour += 1

        # Salvar decisões
        self.decision_history.extend(decisions)

        logger.info(
            f"Review complete: {len(decisions)} decisions, "
            f"{sum(1 for d in decisions if d.executed)} executed"
        )

        return modified_schedule, decisions

    def _calculate_statistics(self, schedule: Schedule) -> Dict[str, Any]:
        """Calcula estatísticas da grade"""

        if not schedule.content:
            return {
                "music_percentage": 0,
                "variety_score": 0,
                "quality_score": 0,
                "theme_distribution": {},
                "artist_frequency": {}
            }

        total_items = len(schedule.content)

        # % de música
        music_count = sum(
            1 for c in schedule.content
            if c.metadata.content_type.value == "music"
        )
        music_percentage = music_count / total_items

        # Score médio de qualidade
        quality_score = sum(c.score for c in schedule.content) / total_items

        # Distribuição de temas
        theme_counts = {}
        for content in schedule.content:
            for theme in content.metadata.themes:
                theme_counts[theme] = theme_counts.get(theme, 0) + 1

        # Frequência de artistas
        artist_counts = {}
        for content in schedule.content:
            if content.metadata.artist:
                artist = content.metadata.artist
                artist_counts[artist] = artist_counts.get(artist, 0) + 1

        # Score de variedade (baseado em diversidade de temas e artistas)
        unique_themes = len(theme_counts)
        unique_artists = len(artist_counts)
        variety_score = min(1.0, (unique_themes + unique_artists) / (total_items * 0.5))

        return {
            "music_percentage": music_percentage,
            "quality_score": quality_score,
            "variety_score": variety_score,
            "theme_distribution": theme_counts,
            "artist_frequency": artist_counts
        }

    def _identify_issues(self, schedule: Schedule, stats: Dict[str, Any]) -> List[CuratorSuggestion]:
        """Identifica problemas na grade"""

        issues = []

        # 1. Checar quota de música
        target_music = self.owner_card.get("quotas", {}).get("music_percentage", 25) / 100
        music_diff = abs(stats["music_percentage"] - target_music)

        if music_diff > 0.10:  # +/- 10%
            severity = min(1.0, music_diff * 2)
            issues.append(CuratorSuggestion(
                issue_type=IssueType.LACK_OF_MUSIC if stats["music_percentage"] < target_music else IssueType.IMBALANCE,
                severity=severity,
                description=f"Music quota {stats['music_percentage']*100:.1f}% vs target {target_music*100:.1f}%",
                suggested_action=ActionType.INJECT if stats["music_percentage"] < target_music else ActionType.SWAP,
                reasoning="Music percentage deviates significantly from target quota",
                confidence=0.85
            ))

        # 2. Checar repetição de artista
        for artist, count in stats["artist_frequency"].items():
            if count > 2:  # Mais de 2x
                issues.append(CuratorSuggestion(
                    issue_type=IssueType.REPETITION,
                    severity=min(1.0, count / 5),
                    description=f"Artist '{artist}' appears {count} times",
                    suggested_action=ActionType.REORDER,
                    reasoning="Too many appearances of same artist in short timeframe",
                    confidence=0.90,
                    action_details={"artist": artist, "count": count}
                ))

        # 3. Checar variedade
        if stats["variety_score"] < 0.5:
            issues.append(CuratorSuggestion(
                issue_type=IssueType.MONOTONOUS,
                severity=1.0 - stats["variety_score"],
                description=f"Low variety score: {stats['variety_score']:.2f}",
                suggested_action=ActionType.SWAP,
                reasoning="Schedule lacks thematic diversity",
                confidence=0.80
            ))

        # 4. Checar qualidade
        if stats["quality_score"] < 0.6:
            issues.append(CuratorSuggestion(
                issue_type=IssueType.QUALITY_ISSUE,
                severity=1.0 - stats["quality_score"],
                description=f"Low quality score: {stats['quality_score']:.2f}",
                suggested_action=ActionType.SWAP,
                reasoning="Average quality below acceptable threshold",
                confidence=0.75
            ))

        # 5. Usar Claude para análise mais profunda (se disponível)
        if self.client and len(schedule.content) > 0:
            try:
                claude_issues = self._claude_analysis(schedule, stats)
                issues.extend(claude_issues)
            except Exception as e:
                logger.error(f"Claude analysis failed: {e}")

        return issues

    def _claude_analysis(self, schedule: Schedule, stats: Dict[str, Any]) -> List[CuratorSuggestion]:
        """Usa Claude para análise mais profunda"""

        # Preparar contexto
        content_summary = []
        for i, sc in enumerate(schedule.content[:20]):  # Primeiros 20
            content_summary.append({
                "position": i,
                "title": sc.metadata.title,
                "type": sc.metadata.content_type.value,
                "artist": sc.metadata.artist,
                "themes": sc.metadata.themes,
                "duration_min": sc.metadata.duration_seconds / 60
            })

        prompt = f"""Você é um curador de TV experiente. Analise esta grade de programação e identifique problemas.

Estatísticas:
- Total de items: {len(schedule.content)}
- Música: {stats['music_percentage']*100:.1f}%
- Score de variedade: {stats['variety_score']:.2f}
- Score de qualidade: {stats['quality_score']:.2f}

Primeiros 20 items:
{content_summary}

Identifique até 3 problemas principais (se houver):
1. Repetição excessiva?
2. Sequência monótona/cansativa?
3. Desbalanceamento temático?

Para cada problema, retorne JSON:
{{
    "issue": "repetition|monotonous|imbalance",
    "severity": 0.0-1.0,
    "description": "descrição breve",
    "confidence": 0.0-1.0
}}

Retorne apenas JSON array, nada mais."""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}]
            )

            # Parse resposta
            import json
            content_text = response.content[0].text

            # Extrair JSON (pode estar em markdown code block)
            if "```" in content_text:
                content_text = content_text.split("```")[1]
                if content_text.startswith("json"):
                    content_text = content_text[4:]

            results = json.loads(content_text.strip())

            # Converter para CuratorSuggestions
            suggestions = []
            for result in results:
                issue_map = {
                    "repetition": IssueType.REPETITION,
                    "monotonous": IssueType.MONOTONOUS,
                    "imbalance": IssueType.IMBALANCE
                }

                suggestions.append(CuratorSuggestion(
                    issue_type=issue_map.get(result["issue"], IssueType.MONOTONOUS),
                    severity=result["severity"],
                    description=result["description"],
                    suggested_action=ActionType.REORDER,
                    reasoning="Identified by Claude AI analysis",
                    confidence=result["confidence"]
                ))

            return suggestions

        except Exception as e:
            logger.error(f"Claude analysis parsing failed: {e}")
            return []

    def _calculate_health(self, stats: Dict[str, Any], issues: List[CuratorSuggestion]) -> float:
        """Calcula score de saúde geral da grade"""

        # Base: scores de qualidade e variedade
        base_health = (stats["quality_score"] + stats["variety_score"]) / 2

        # Penalizar por issues
        if issues:
            avg_severity = sum(i.severity for i in issues) / len(issues)
            penalty = avg_severity * 0.3
            base_health -= penalty

        return max(0.0, min(1.0, base_health))

    def _make_decision(
        self,
        suggestion: CuratorSuggestion,
        schedule: Schedule
    ) -> CuratorDecision:
        """
        Decide se executa ou apenas sugere uma ação.
        """

        # Verificar se pode agir
        can_act = (
            suggestion.confidence >= self.limits.min_confidence_to_act and
            self.limits.changes_this_hour < self.limits.max_changes_per_hour
        )

        # Regras de auto-execução (do owner card)
        auto_act_rules = self.curator_config.get("auto_act_rules", [])
        should_auto_act = False

        for rule in auto_act_rules:
            condition = rule.get("condition", "")

            # Avaliar condição simplificada
            if "confidence >=" in condition:
                threshold = float(condition.split(">=")[1].strip())
                if suggestion.confidence >= threshold:
                    should_auto_act = True
                    break

        # Decisão final
        will_execute = can_act and should_auto_act

        decision = CuratorDecision(
            suggestion=suggestion,
            action_taken=suggestion.suggested_action if will_execute else ActionType.SUGGEST,
            executed=will_execute,
            auto_executed=should_auto_act,
            reasoning=(
                f"Confidence {suggestion.confidence:.2f}, "
                f"can_act={can_act}, auto_act={should_auto_act}"
            )
        )

        return decision

    def _apply_decision(self, schedule: Schedule, decision: CuratorDecision) -> Schedule:
        """
        Aplica uma decisão ao schedule.
        Por enquanto, placeholder — implementação real virá.
        """

        # TODO: Implementar aplicação de ações
        # - REORDER: reordenar items
        # - SWAP: trocar items
        # - INJECT: adicionar novo conteúdo
        # - SKIP: remover item

        logger.info(f"Applying decision: {decision.action_taken}")

        # Por enquanto, retorna schedule sem modificação
        decision.items_affected = 0
        decision.success = True

        return schedule

    def _reset_limits_if_needed(self):
        """Reset counters se passou 1 hora"""

        if datetime.now() - self.limits.last_reset > timedelta(hours=1):
            self.limits.changes_this_hour = 0
            self.limits.last_reset = datetime.now()
            logger.debug("Curator limits reset")

    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do curador"""

        return {
            "enabled": self.enabled,
            "changes_this_hour": self.limits.changes_this_hour,
            "total_decisions": len(self.decision_history),
            "executed_decisions": sum(1 for d in self.decision_history if d.executed),
            "limits": self.limits.model_dump()
        }
