#!/bin/bash
# Installation script for Voice Assistant
# Run this script on Raspberry Pi to set up the complete environment

set -e  # Exit on error

echo "=================================================="
echo "  Voice Assistant Installation Script"
echo "=================================================="
echo ""

# Check if running on Raspberry Pi
if ! grep -q "Raspberry Pi" /proc/cpuinfo 2>/dev/null; then
    echo "⚠️  Warning: This script is designed for Raspberry Pi"
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Update system
echo "📦 Updating system packages..."
sudo apt update

# Install system dependencies
echo "📦 Installing system dependencies..."
sudo apt install -y \
    build-essential \
    cmake \
    git \
    python3-pip \
    python3-venv \
    portaudio19-dev \
    alsa-utils

# Create Python virtual environment
echo "🐍 Creating Python virtual environment..."
python3 -m venv .venv
source .venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Install whisper.cpp
echo "🎙️  Installing whisper.cpp..."
if [ ! -d "../whisper.cpp" ]; then
    cd ..
    git clone https://github.com/ggerganov/whisper.cpp.git
    cd whisper.cpp
    make
    echo "✅ whisper.cpp compiled successfully"
    
    # Download base model
    echo "📥 Downloading Whisper base model..."
    bash ./models/download-ggml-model.sh base
    echo "✅ Model downloaded"
    
    cd ../assistant
else
    echo "✅ whisper.cpp already exists"
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p logs/audio
mkdir -p models
mkdir -p config

# Copy configuration template
if [ ! -f "config/.env" ]; then
    echo "📝 Creating configuration file..."
    cp config/.env.example config/.env
    echo "⚠️  IMPORTANT: Edit config/.env and add your API keys!"
else
    echo "✅ Configuration file already exists"
fi

# Test audio device
echo ""
echo "🎤 Testing audio devices..."
arecord -l || echo "⚠️  No audio devices found"

echo ""
echo "=================================================="
echo "  Installation Complete! ✅"
echo "=================================================="
echo ""
echo "Next steps:"
echo "1. Edit config/.env and add your API keys:"
echo "   - DEEPSEEK_API_KEY"
echo "   - PORCUPINE_ACCESS_KEY"
echo ""
echo "2. Update paths in config/.env:"
echo "   - WHISPER_CPP_PATH"
echo "   - WHISPER_MODEL_PATH"
echo "   - PORCUPINE_MODEL_PATH"
echo ""
echo "3. Activate virtual environment:"
echo "   source .venv/bin/activate"
echo ""
echo "4. Run the assistant:"
echo "   python src/main.py"
echo ""
echo "For detailed instructions, see:"
echo "   specs/001-voice-assistant/quickstart.md"
echo ""
