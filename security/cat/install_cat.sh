#!/bin/bash
# CAT Framework Installation Script
# GPU-Accelerated Fully Homomorphic Encryption

set -e

echo "🔐 Installing CAT Framework for GPU-Accelerated FHE"
echo "================================================="

# Check for CUDA
if ! command -v nvcc &> /dev/null; then
    echo "❌ CUDA not found. Please install CUDA Toolkit 12.0+"
    echo "   Download from: https://developer.nvidia.com/cuda-toolkit"
    exit 1
fi

echo "✅ CUDA found: $(nvcc --version | grep release)"

# Check for GPU
if ! command -v nvidia-smi &> /dev/null; then
    echo "❌ nvidia-smi not found. No NVIDIA GPU detected."
    exit 1
fi

echo "✅ GPU detected:"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# Create virtual environment
echo "📦 Creating Python virtual environment..."
python3 -m venv /app/security/cat/venv
source /app/security/cat/venv/bin/activate

# Install dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install numpy torch torchvision
pip install cupy-cuda12x  # Adjust for your CUDA version

# Clone CAT framework (if available)
echo "📥 Checking for CAT framework..."
if [ ! -d "/app/security/cat/CAT" ]; then
    echo "⚠️  CAT framework repository not found."
    echo "   The framework may not be publicly released yet."
    echo "   Check: https://github.com/encryptorion-lab/ for updates"
    echo "   Or contact authors: https://arxiv.org/abs/2503.22227"
else
    echo "✅ CAT framework found"
    cd /app/security/cat/CAT
    pip install -r requirements.txt
    python setup.py install
fi

echo ""
echo "✅ CAT setup complete (dependencies installed)"
echo "⚠️  Note: CAT source code may require author contact"
echo "📧 Paper: https://arxiv.org/abs/2503.22227"
echo ""
echo "Example usage:"
echo "  source /app/security/cat/venv/bin/activate"
echo "  python /app/security/cat/cat_service.py"
