# CreativeSync GPU Infrastructure Guide

## Overview
This guide covers deploying open-source AI models on AMD GPUs with ROCm for zero-latency video generation with enterprise-grade security.

## 1. Hardware Requirements

### Small Deployment (Development/Testing)
- **GPUs**: 1-2x AMD Radeon RX 7900 XTX or MI100
- **RAM**: 64GB DDR4/DDR5
- **Storage**: 2TB NVMe SSD (encrypted)
- **Network**: 10Gbps NIC
- **Cost**: ~$5,000-8,000

### Medium Deployment (Small Production)
- **GPUs**: 4x AMD Radeon RX 7900 XTX or MI210
- **RAM**: 256GB DDR4/DDR5 ECC
- **Storage**: 4TB NVMe RAID 10 + TPM 2.0
- **Network**: 25-40Gbps NIC
- **Security**: Hardware TPM, disk encryption
- **Cost**: ~$15,000-25,000

### Large Deployment (Enterprise/Cluster)
- **Nodes**: 4-16 servers
- **GPUs per node**: 4-8x AMD Instinct MI250X or MI300
- **RAM per node**: 1-2TB DDR5 ECC
- **Storage per node**: 8TB NVMe + Ceph cluster
- **Network**: 100Gbps InfiniBand
- **Security**: AMD SEV (confidential compute), HSM for keys
- **Cost**: $200,000-1,000,000+

## 2. Software Stack Installation

### Base OS Setup (Ubuntu 22.04 LTS)

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install essential packages
sudo apt install -y build-essential cmake git wget curl \
  linux-headers-$(uname -r) dkms software-properties-common

# Kernel hardening
sudo apt install -y apparmor apparmor-utils auditd
sudo systemctl enable apparmor auditd

# Install ROCm 5.7+
wget https://repo.radeon.com/amdgpu-install/5.7/ubuntu/jammy/amdgpu-install_5.7.50700-1_all.deb
sudo apt install -y ./amdgpu-install_5.7.50700-1_all.deb
sudo amdgpu-install --usecase=rocm --no-dkms

# Add user to groups
sudo usermod -a -G render,video $LOGNAME

# Verify ROCm installation
rocm-smi
rocminfo
```

### PyTorch with ROCm

```bash
# Create virtual environment
python3 -m venv /opt/creativeai
source /opt/creativeai/bin/activate

# Install PyTorch with ROCm support
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/rocm5.7

# Verify GPU access
python3 -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.device_count())"
```

### Model Serving Stack

```bash
# TorchServe
pip install torchserve torch-model-archiver torch-workflow-archiver

# Ray for distributed training
pip install 'ray[default,serve]'

# Hugging Face Transformers
pip install transformers accelerate diffusers

# Additional ML libraries
pip install opencv-python pillow numpy scipy
```

## 3. Security Hardening

### Disk Encryption (LUKS)

```bash
# Encrypt data partition
sudo cryptsetup luksFormat /dev/nvme1n1
sudo cryptsetup luksOpen /dev/nvme1n1 encrypted_data
sudo mkfs.ext4 /dev/mapper/encrypted_data

# Mount encrypted partition
sudo mkdir /mnt/encrypted_data
sudo mount /dev/mapper/encrypted_data /mnt/encrypted_data

# Auto-mount with TPM
sudo systemd-cryptenroll --tpm2-device=auto /dev/nvme1n1
```

### Network Security (Multi-hop VPN)

```bash
# Install WireGuard
sudo apt install -y wireguard

# Generate keys
wg genkey | tee privatekey | wg pubkey > publickey

# Configure WireGuard (/etc/wireguard/wg0.conf)
sudo nano /etc/wireguard/wg0.conf
```

```ini
[Interface]
PrivateKey = <YOUR_PRIVATE_KEY>
Address = 10.0.0.1/24
ListenPort = 51820

[Peer]
PublicKey = <PEER_PUBLIC_KEY>
AllowedIPs = 10.0.0.0/24
Endpoint = <PEER_IP>:51820
PersistentKeepalive = 25
```

```bash
# Enable WireGuard
sudo systemctl enable wg-quick@wg0
sudo systemctl start wg-quick@wg0

# Install OpenVPN (second hop)
sudo apt install -y openvpn

# Install Shadowsocks (third hop)
sudo apt install -y shadowsocks-libev
```

### HashiCorp Vault Setup

```bash
# Install Vault
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update && sudo apt install -y vault

# Initialize Vault
vault server -dev # For development
# For production, use proper configuration with HSM
```

### Runtime Security (Falco)

```bash
# Install Falco
curl -s https://falco.org/repo/falcosecurity-3672BA8F.asc | sudo apt-key add -
echo "deb https://download.falco.org/packages/deb stable main" | sudo tee -a /etc/apt/sources.list.d/falcosecurity.list
sudo apt update && sudo apt install -y falco

# Start Falco
sudo systemctl enable falco
sudo systemctl start falco
```

## 4. AI Model Pipeline

### Model Download Script

```bash
#!/bin/bash
# Download open-source models from Hugging Face

MODELS_DIR="/mnt/encrypted_data/models"
mkdir -p $MODELS_DIR

# LTX Video
git clone https://github.com/Lightricks/LTX-Video.git $MODELS_DIR/ltx-video

# WAN models
wget -O $MODELS_DIR/wan-2.2.pth https://huggingface.co/Wan-Video/Wan-2.2/resolve/main/model.pth

# UniAnimate-DiT
git clone https://github.com/ali-vilab/UniAnimate.git $MODELS_DIR/unianimate

# SkyReel
git clone https://github.com/SkyReel/SkyReel-v2.git $MODELS_DIR/skyreel

echo "Models downloaded to $MODELS_DIR"
```

### Inference Pipeline

See `/app/infrastructure/inference_pipeline.py` for complete implementation.

## 5. Kubernetes Deployment

### Install K3s (Lightweight Kubernetes)

```bash
curl -sfL https://get.k3s.io | sh -
sudo kubectl get nodes
```

### GPU Operator for AMD

```bash
# Install AMD GPU Operator
kubectl apply -f https://raw.githubusercontent.com/RadeonOpenCompute/k8s-device-plugin/master/k8s-ds-amdgpu-dp.yaml
```

## 6. Monitoring & Observability

### Prometheus + Grafana

```bash
# Install via Helm
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install prometheus prometheus-community/kube-prometheus-stack
```

### GPU Metrics

```bash
# Install ROCm SMI exporter
pip install rocm-smi-exporter
```

## 7. Performance Optimization

### Mixed Precision Training

```python
from torch.cuda.amp import autocast, GradScaler

scaler = GradScaler()

with autocast():
    output = model(input)
    loss = criterion(output, target)

scaler.scale(loss).backward()
scaler.step(optimizer)
scaler.update()
```

### Dynamic Batching

```python
import torch
from collections import deque
import time

class DynamicBatcher:
    def __init__(self, max_batch_size=32, max_wait_ms=200):
        self.max_batch_size = max_batch_size
        self.max_wait_ms = max_wait_ms
        self.queue = deque()
        
    def add_request(self, request):
        self.queue.append((time.time(), request))
        
    def get_batch(self):
        batch = []
        cutoff_time = time.time() - (self.max_wait_ms / 1000)
        
        while len(batch) < self.max_batch_size and self.queue:
            timestamp, request = self.queue[0]
            if timestamp < cutoff_time or len(batch) > 0:
                self.queue.popleft()
                batch.append(request)
            else:
                break
                
        return batch
```

## 8. Deployment Checklist

### Pre-Production
- [ ] Hardware installed and tested
- [ ] ROCm drivers verified
- [ ] PyTorch GPU access confirmed
- [ ] Models downloaded and tested
- [ ] Disk encryption enabled
- [ ] VPN chain configured
- [ ] Vault initialized with HSM
- [ ] Falco monitoring active
- [ ] Kubernetes cluster operational
- [ ] GPU scheduling working

### Production
- [ ] Load balancing configured
- [ ] Auto-scaling policies set
- [ ] Backup strategy implemented
- [ ] Disaster recovery plan
- [ ] Security audit completed
- [ ] Penetration testing done
- [ ] Performance benchmarks met
- [ ] Documentation complete

## 9. Estimated Performance

### Single AMD MI250X (128GB HBM2e)
- **LTX Video**: 5-10 seconds per 5-second clip (1024x576)
- **Throughput**: 12-24 clips/minute
- **Batch size**: 2-4

### 4x AMD MI250X Cluster
- **Throughput**: 48-96 clips/minute
- **Latency**: <2 seconds with pipeline parallelism
- **Concurrent users**: 50-100

### 16-node Cluster (64 GPUs)
- **Throughput**: 768-1536 clips/minute
- **Latency**: <1 second
- **Concurrent users**: 1000+

## 10. Cost Analysis

### Small Setup
- **Initial**: $8,000 (hardware)
- **Monthly**: $200 (electricity + cooling)
- **Per clip**: $0.01-0.02

### Medium Setup
- **Initial**: $25,000
- **Monthly**: $800
- **Per clip**: $0.005-0.01

### Large Cluster
- **Initial**: $500,000
- **Monthly**: $15,000
- **Per clip**: $0.001-0.002

## Support & Resources

- **ROCm Documentation**: https://rocm.docs.amd.com/
- **PyTorch ROCm**: https://pytorch.org/get-started/locally/
- **CreativeSync Community**: [Your Discord/Forum]
- **Technical Support**: support@creativesync.ai
