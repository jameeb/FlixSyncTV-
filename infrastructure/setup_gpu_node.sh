#!/bin/bash

# CreativeSync GPU Node Setup Script
# For AMD GPUs with ROCm on Ubuntu 22.04 LTS

set -e

echo "=== CreativeSync GPU Infrastructure Setup ==="

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo "Please run as root (sudo)"
    exit 1
fi

# Configuration
ROCM_VERSION="5.7"
PYTHON_VERSION="3.10"
INSTALL_DIR="/opt/creativeai"
MODELS_DIR="/mnt/encrypted_data/models"
USER="creativeai"

# 1. System Update
echo "[1/10] Updating system..."
apt update && apt upgrade -y

# 2. Install dependencies
echo "[2/10] Installing dependencies..."
apt install -y \
    build-essential cmake git wget curl \
    linux-headers-$(uname -r) dkms \
    python${PYTHON_VERSION} python${PYTHON_VERSION}-venv python3-pip \
    apparmor apparmor-utils auditd \
    wireguard openvpn shadowsocks-libev \
    htop nvtop iotop

# 3. Install ROCm
echo "[3/10] Installing ROCm ${ROCM_VERSION}..."
wget https://repo.radeon.com/amdgpu-install/${ROCM_VERSION}/ubuntu/jammy/amdgpu-install_${ROCM_VERSION}.50700-1_all.deb
apt install -y ./amdgpu-install_${ROCM_VERSION}.50700-1_all.deb
amdgpu-install --usecase=rocm --no-dkms -y
rm amdgpu-install_${ROCM_VERSION}.50700-1_all.deb

# 4. Create user
echo "[4/10] Creating user ${USER}..."
if ! id "$USER" &>/dev/null; then
    useradd -m -s /bin/bash $USER
    usermod -a -G render,video,sudo $USER
fi

# 5. Setup Python environment
echo "[5/10] Setting up Python environment..."
mkdir -p $INSTALL_DIR
python${PYTHON_VERSION} -m venv $INSTALL_DIR/venv
source $INSTALL_DIR/venv/bin/activate

# 6. Install PyTorch with ROCm
echo "[6/10] Installing PyTorch with ROCm..."
pip install --upgrade pip
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/rocm${ROCM_VERSION}

# 7. Install AI/ML libraries
echo "[7/10] Installing ML libraries..."
pip install \
    transformers accelerate diffusers \
    opencv-python pillow numpy scipy \
    torchserve torch-model-archiver \
    'ray[default,serve]' \
    redis celery \
    fastapi uvicorn \
    pydantic python-multipart \
    aiohttp

# 8. Setup disk encryption
echo "[8/10] Configuring disk encryption..."
apt install -y cryptsetup
# Note: Actual encryption must be done manually per disk

# 9. Install monitoring tools
echo "[9/10] Installing monitoring..."
apt install -y prometheus-node-exporter
systemctl enable prometheus-node-exporter
systemctl start prometheus-node-exporter

# Install Falco
curl -s https://falco.org/repo/falcosecurity-3672BA8F.asc | apt-key add -
echo "deb https://download.falco.org/packages/deb stable main" | tee -a /etc/apt/sources.list.d/falcosecurity.list
apt update && apt install -y falco
systemctl enable falco
systemctl start falco

# 10. Security hardening
echo "[10/10] Applying security hardening..."
# Enable AppArmor
systemctl enable apparmor
systemctl start apparmor

# Enable auditd
systemctl enable auditd
systemctl start auditd

# Firewall
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp  # SSH
ufw allow 51820/udp  # WireGuard
ufw --force enable

# Disable root SSH login
sed -i 's/#PermitRootLogin yes/PermitRootLogin no/' /etc/ssh/sshd_config
systemctl reload sshd

# Set ownership
chown -R $USER:$USER $INSTALL_DIR

echo ""
echo "=== Setup Complete ==="
echo "ROCm version: $(rocm-smi --showproductname)"
echo "Python environment: $INSTALL_DIR/venv"
echo "To activate: source $INSTALL_DIR/venv/bin/activate"
echo ""
echo "Next steps:"
echo "1. Configure VPN (WireGuard)"
echo "2. Setup HashiCorp Vault"
echo "3. Download AI models"
echo "4. Configure Kubernetes (if cluster)"
echo "5. Test GPU access: python -c 'import torch; print(torch.cuda.is_available())'"
echo ""
