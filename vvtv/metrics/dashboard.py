"""
Dashboard — Painel web simples de métricas
"""

from flask import Flask, jsonify, render_template_string
from typing import Dict, Any
from loguru import logger


DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>VVTV Dashboard</title>
    <meta http-equiv="refresh" content="10">
    <style>
        body { font-family: monospace; padding: 20px; background: #1a1a1a; color: #0f0; }
        .metric { margin: 10px 0; padding: 10px; background: #0a0a0a; border-left: 3px solid #0f0; }
        .metric-name { font-weight: bold; }
        .metric-value { font-size: 1.2em; margin-left: 20px; }
        .health { font-size: 2em; text-align: center; margin: 20px 0; }
        .health.good { color: #0f0; }
        .health.warn { color: #ff0; }
        .health.bad { color: #f00; }
        h1 { text-align: center; border-bottom: 2px solid #0f0; padding-bottom: 10px; }
    </style>
</head>
<body>
    <h1>╔═══ VVTV — TV 24/7 Autônoma ═══╗</h1>

    <div class="health {{ health_class }}">
        SAÚDE: {{ health }}%
    </div>

    <div class="metric">
        <span class="metric-name">BUFFER:</span>
        <span class="metric-value">{{ buffer_minutes }} minutos</span>
    </div>

    <div class="metric">
        <span class="metric-name">FILA:</span>
        <span class="metric-value">{{ queue_size }} items</span>
    </div>

    <div class="metric">
        <span class="metric-name">DESCOBERTAS (hoje):</span>
        <span class="metric-value">{{ discoveries_today }}</span>
    </div>

    <div class="metric">
        <span class="metric-name">DOWNLOADS (sucesso):</span>
        <span class="metric-value">{{ downloads_success }} / {{ downloads_total }}</span>
    </div>

    <div class="metric">
        <span class="metric-name">QUALIDADE MÉDIA:</span>
        <span class="metric-value">{{ avg_quality }}%</span>
    </div>

    <div class="metric">
        <span class="metric-name">STREAM ATIVO:</span>
        <span class="metric-value">{{ stream_status }}</span>
    </div>

    <div class="metric">
        <span class="metric-name">ÚLTIMA ATUALIZAÇÃO:</span>
        <span class="metric-value">{{ timestamp }}</span>
    </div>
</body>
</html>
"""


class Dashboard:
    """
    Dashboard web simples para visualizar métricas.
    """

    def __init__(self, metrics_collector, port: int = 8080):
        self.metrics = metrics_collector
        self.port = port
        self.app = Flask(__name__)

        # Rotas
        self.app.route("/")(self.index)
        self.app.route("/api/metrics")(self.api_metrics)

    def index(self):
        """Página principal"""

        # Obter métricas
        health = self.metrics.calculate_health()
        summary = self.metrics.get_summary()
        metrics = summary["metrics"]

        health_class = "good" if health >= 0.8 else ("warn" if health >= 0.5 else "bad")

        return render_template_string(
            DASHBOARD_HTML,
            health=int(health * 100),
            health_class=health_class,
            buffer_minutes=metrics.get("buffer_minutes", 0),
            queue_size=metrics.get("queue_size", 0),
            discoveries_today=metrics.get("discoveries_today", 0),
            downloads_success=metrics.get("downloads_successful", 0),
            downloads_total=metrics.get("downloads_total", 0),
            avg_quality=int(metrics.get("avg_quality_score", 0) * 100),
            stream_status="✓ ATIVO" if metrics.get("stream_active") else "✗ INATIVO",
            timestamp=summary["timestamp"]
        )

    def api_metrics(self):
        """API JSON de métricas"""
        return jsonify(self.metrics.get_summary())

    def run(self):
        """Inicia dashboard"""
        logger.info(f"Starting dashboard on http://localhost:{self.port}")
        self.app.run(host="0.0.0.0", port=self.port)
