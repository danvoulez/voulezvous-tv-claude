"""
Quality Processor — Processa e valida qualidade de mídia
"""

import json
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
from loguru import logger

from .models import QualityReport, QualityStandards, QualityStatus, ProcessingAction


class QualityProcessor:
    """
    Processa e valida qualidade de arquivos de mídia.
    Usa ffmpeg/ffprobe para análise e processamento.
    """

    def __init__(self, standards: QualityStandards, output_dir: str = "./processed"):
        self.standards = standards
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def analyze(self, file_path: Path) -> QualityReport:
        """
        Analisa qualidade de um arquivo.
        """
        logger.info(f"Analyzing quality: {file_path.name}")
        start_time = datetime.now()

        # Extrair informações com ffprobe
        info = self._probe_file(file_path)

        # Calcular scores
        video_score, video_issues = self._evaluate_video(info)
        audio_score, audio_issues = self._evaluate_audio(info)

        overall_score = (video_score + audio_score) / 2

        # Determinar status
        if overall_score >= 0.9:
            status = QualityStatus.EXCELLENT
        elif overall_score >= 0.75:
            status = QualityStatus.GOOD
        elif overall_score >= 0.6:
            status = QualityStatus.ACCEPTABLE
        elif overall_score >= 0.4:
            status = QualityStatus.POOR
        else:
            status = QualityStatus.FAILED

        # Criar relatório
        report = QualityReport(
            file_path=file_path,
            file_size_mb=file_path.stat().st_size / (1024 * 1024),
            duration_seconds=float(info.get("format", {}).get("duration", 0)),
            video_codec=info.get("video_codec"),
            video_resolution=info.get("video_resolution"),
            video_bitrate_mbps=info.get("video_bitrate_mbps"),
            video_fps=info.get("video_fps"),
            video_quality_score=video_score,
            audio_codec=info.get("audio_codec"),
            audio_channels=info.get("audio_channels"),
            audio_bitrate_kbps=info.get("audio_bitrate_kbps"),
            audio_sample_rate=info.get("audio_sample_rate"),
            audio_loudness_lufs=info.get("audio_loudness"),
            audio_quality_score=audio_score,
            overall_quality=status,
            overall_score=overall_score,
            issues=video_issues + audio_issues,
            processing_time_seconds=(datetime.now() - start_time).total_seconds()
        )

        logger.info(
            f"Analysis complete: {status.value} (score: {overall_score:.2f})"
        )

        return report

    def process(self, file_path: Path, report: QualityReport) -> Path:
        """
        Processa arquivo baseado no relatório de qualidade.
        Retorna path do arquivo processado.
        """
        logger.info(f"Processing: {file_path.name}")

        output_path = self.output_dir / f"processed_{file_path.name}"

        actions = []

        # Determinar ações necessárias
        needs_audio_norm = self._needs_audio_normalization(report)
        needs_remux = self._needs_remux(report)

        # Construir comando ffmpeg
        cmd = ["ffmpeg", "-i", str(file_path), "-y"]

        if needs_remux:
            # Remux (copy streams, novo container)
            cmd.extend(["-c", "copy"])
            actions.append(ProcessingAction.REMUX)
            logger.info("Will remux to MP4")

        if needs_audio_norm:
            # Normalizar áudio
            target_lufs = self.standards.target_loudness_lufs
            cmd.extend([
                "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11",
                "-c:v", "copy"  # Não recodificar vídeo
            ])
            actions.append(ProcessingAction.NORMALIZE_AUDIO)
            logger.info(f"Will normalize audio to {target_lufs} LUFS")

        # Output
        cmd.append(str(output_path))

        # Executar
        try:
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=300
            )

            if result.returncode == 0:
                report.processing_applied = actions
                logger.info(f"Processing complete: {output_path.name}")
                return output_path
            else:
                error = result.stderr.decode()
                logger.error(f"Processing failed: {error}")
                return file_path  # Retornar original se falhar

        except Exception as e:
            logger.error(f"Processing error: {e}")
            return file_path

    def validate(self, report: QualityReport) -> bool:
        """
        Valida se arquivo atende padrões mínimos.
        Retorna True se passou.
        """
        if report.overall_quality == QualityStatus.FAILED:
            return False

        # Checar resolução mínima
        if report.video_resolution:
            width, height = map(int, report.video_resolution.split("x"))
            if width < self.standards.min_resolution_width or \
               height < self.standards.min_resolution_height:
                logger.warning(f"Resolution too low: {report.video_resolution}")
                return False

        # Checar bitrate mínimo
        if report.video_bitrate_mbps and \
           report.video_bitrate_mbps < self.standards.min_video_bitrate_mbps:
            logger.warning(f"Video bitrate too low: {report.video_bitrate_mbps}")
            return False

        # Checar áudio
        if report.audio_bitrate_kbps and \
           report.audio_bitrate_kbps < self.standards.min_audio_bitrate_kbps:
            logger.warning(f"Audio bitrate too low: {report.audio_bitrate_kbps}")
            return False

        logger.info("Quality validation passed")
        return True

    def _probe_file(self, file_path: Path) -> Dict[str, Any]:
        """Usa ffprobe para extrair informações do arquivo"""

        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(file_path)
        ]

        try:
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30
            )

            if result.returncode != 0:
                logger.error(f"ffprobe failed: {result.stderr.decode()}")
                return {}

            data = json.loads(result.stdout.decode())

            # Extrair informações relevantes
            info = {"format": data.get("format", {})}

            # Streams
            for stream in data.get("streams", []):
                if stream["codec_type"] == "video":
                    info["video_codec"] = stream.get("codec_name")
                    info["video_resolution"] = f"{stream.get('width', 0)}x{stream.get('height', 0)}"
                    info["video_fps"] = eval(stream.get("r_frame_rate", "0/1"))

                    if "bit_rate" in stream:
                        info["video_bitrate_mbps"] = int(stream["bit_rate"]) / 1_000_000

                elif stream["codec_type"] == "audio":
                    info["audio_codec"] = stream.get("codec_name")
                    info["audio_channels"] = stream.get("channels")
                    info["audio_sample_rate"] = stream.get("sample_rate")

                    if "bit_rate" in stream:
                        info["audio_bitrate_kbps"] = int(stream["bit_rate"]) / 1000

            return info

        except Exception as e:
            logger.error(f"Probe error: {e}")
            return {}

    def _evaluate_video(self, info: Dict[str, Any]) -> tuple[float, list[str]]:
        """Avalia qualidade do vídeo"""

        score = 1.0
        issues = []

        # Codec
        codec = info.get("video_codec")
        if codec not in self.standards.acceptable_video_codecs:
            issues.append(f"Video codec '{codec}' not in acceptable list")
            score -= 0.2

        # Resolução
        resolution = info.get("video_resolution")
        if resolution:
            try:
                width, height = map(int, resolution.split("x"))

                if width < self.standards.min_resolution_width:
                    issues.append(f"Width {width} < {self.standards.min_resolution_width}")
                    score -= 0.3

                if height < self.standards.min_resolution_height:
                    issues.append(f"Height {height} < {self.standards.min_resolution_height}")
                    score -= 0.3

            except ValueError:
                issues.append(f"Invalid resolution format: {resolution}")
                score -= 0.2

        # Bitrate
        bitrate = info.get("video_bitrate_mbps")
        if bitrate and bitrate < self.standards.min_video_bitrate_mbps:
            issues.append(f"Bitrate {bitrate:.1f} < {self.standards.min_video_bitrate_mbps}")
            score -= 0.3

        return max(0.0, score), issues

    def _evaluate_audio(self, info: Dict[str, Any]) -> tuple[float, list[str]]:
        """Avalia qualidade do áudio"""

        score = 1.0
        issues = []

        # Codec
        codec = info.get("audio_codec")
        if codec and codec not in self.standards.acceptable_audio_codecs:
            issues.append(f"Audio codec '{codec}' not in acceptable list")
            score -= 0.2

        # Bitrate
        bitrate = info.get("audio_bitrate_kbps")
        if bitrate and bitrate < self.standards.min_audio_bitrate_kbps:
            issues.append(f"Audio bitrate {bitrate:.0f} < {self.standards.min_audio_bitrate_kbps}")
            score -= 0.3

        return max(0.0, score), issues

    def _needs_audio_normalization(self, report: QualityReport) -> bool:
        """Verifica se precisa normalizar áudio"""

        if report.audio_loudness_lufs is None:
            return True  # Se não sabemos, normalizar por segurança

        target = self.standards.target_loudness_lufs
        tolerance = self.standards.loudness_tolerance_db

        diff = abs(report.audio_loudness_lufs - target)
        return diff > tolerance

    def _needs_remux(self, report: QualityReport) -> bool:
        """Verifica se precisa remux"""

        # Remux se container não é MP4 ou se há problemas
        return report.file_path.suffix.lower() != ".mp4" or len(report.issues) > 0
