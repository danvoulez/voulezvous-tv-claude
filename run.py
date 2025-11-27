#!/usr/bin/env python3
"""
VVTV — Launcher
Inicia o sistema VVTV
"""

import sys
import os
from pathlib import Path

# Add vvtv to path
sys.path.insert(0, str(Path(__file__).parent))

from vvtv.core import VVTVEngine
from loguru import logger


def main():
    """Main entry point"""

    # Configurar logging
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    logger.add(
        "./logs/vvtv_{time}.log",
        rotation="1 day",
        retention="30 days",
        level="DEBUG"
    )

    # Criar diretório de logs
    Path("./logs").mkdir(exist_ok=True)

    # Carregar .env se existir
    try:
        from dotenv import load_dotenv
        load_dotenv()
        logger.info("Loaded .env file")
    except ImportError:
        logger.warning("python-dotenv not installed - skipping .env")

    # Iniciar engine
    try:
        engine = VVTVEngine()
        engine.start()

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(0)

    except Exception as e:
        logger.exception(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
