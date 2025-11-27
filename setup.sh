#!/bin/bash
# Setup script para VVTV

set -e

echo "╔═══════════════════════════════════════╗"
echo "║   VVTV — Setup & Installation        ║"
echo "╚═══════════════════════════════════════╝"
echo ""

# Criar diretórios
echo "Creating directories..."
mkdir -p storage/{catalog,schedules,queue,learning,metrics}
mkdir -p downloads
mkdir -p logs

# Copiar config example
if [ ! -f "vvtv/config/owner_card.yaml" ]; then
    echo "Creating owner_card.yaml from example..."
    cp vvtv/config/owner_card.example.yaml vvtv/config/owner_card.yaml
    echo "⚠️  Please edit vvtv/config/owner_card.yaml with your settings"
fi

# Copiar .env example
if [ ! -f ".env" ]; then
    echo "Creating .env from example..."
    cp .env.example .env
    echo "⚠️  Please edit .env with your API keys and settings"
fi

# Criar virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Ativar venv
source venv/bin/activate

# Instalar dependências
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Instalar Playwright browsers
echo "Installing Playwright browsers..."
playwright install chromium

# Verificar ffmpeg
if command -v ffmpeg &> /dev/null; then
    echo "✓ ffmpeg found"
else
    echo "⚠️  ffmpeg not found - please install:"
    echo "   Ubuntu/Debian: sudo apt install ffmpeg"
    echo "   macOS: brew install ffmpeg"
fi

# Verificar yt-dlp
if command -v yt-dlp &> /dev/null; then
    echo "✓ yt-dlp found"
else
    echo "⚠️  yt-dlp not found - installing..."
    pip install yt-dlp
fi

echo ""
echo "╔═══════════════════════════════════════╗"
echo "║   Setup Complete!                    ║"
echo "╚═══════════════════════════════════════╝"
echo ""
echo "Next steps:"
echo "1. Edit vvtv/config/owner_card.yaml with your preferences"
echo "2. Edit .env with your API keys"
echo "3. Run: source venv/bin/activate"
echo "4. Run: python run.py"
echo ""
