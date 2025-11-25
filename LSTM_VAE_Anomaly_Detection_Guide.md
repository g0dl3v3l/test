# LSTM-VAE Anomaly Detection System
## Technical Documentation

---

**Project**: Kubernetes Anomaly Detector  
**Model**: LSTM Variational Autoencoder  
**Date**: September 2025  
**Version**: 1.0  

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture Components](#architecture-components)
3. [How It Works - Step by Step](#how-it-works---step-by-step)
4. [Anomaly Detection Process](#anomaly-detection-process)
5. [Visual Flow Diagram](#visual-flow-diagram)
6. [Key Parameters](#key-parameters)
7. [Why LSTM-VAE is Effective](#why-lstm-vae-is-effective)
8. [Example Use Case](#example-use-case)
9. [Implementation Details](#implementation-details)

---

## Overview

The LSTM-VAE (LSTM Variational Autoencoder) is a deep learning model that combines **LSTM networks** for sequence modeling with **Variational Autoencoder** principles for anomaly detection. It learns to reconstruct normal time series patterns and identifies anomalies when reconstruction fails.

### Key Benefits
- **Temporal Dependencies**: Captures patterns across time
- **Unsupervised Learning**: No need for labeled anomaly data
- **Probabilistic Modeling**: Provides uncertainty estimates
- **Multi-feature Analysis**: Processes multiple metrics simultaneously
- **Real-time Capability**: Fast inference once trained

---

## Architecture Components

### 1. LSTM Encoder

```python
class LSTMEncoder(nn.Module):
    def __init__(self, input_dim, hidden_dim, latent_dim, num_layers):
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True)
        self.fc_mu = nn.Linear(hidden_dim, latent_dim)      # Mean
        self.fc_logvar = nn.Linear(hidden_dim, latent_dim)  # Log variance
```

**Purpose**: Compresses time series windows into a probabilistic latent representation
- **Input**: Time series window `[seq_len, features]`
- **Output**: Latent mean `μ` and log variance `log σ²`

### 2. LSTM Decoder

```python
class LSTMDecoder(nn.Module):
    def __init__(self, latent_dim, hidden_dim, output_dim, num_layers):
        self.fc_h = nn.Linear(latent_dim, hidden_dim * num_layers)  # Hidden state init
        self.fc_c = nn.Linear(latent_dim, hidden_dim * num_layers)  # Cell state init
        self.lstm = nn.LSTM(hidden_dim, hidden_dim, num_layers, batch_first=True)
        self.fc_out = nn.Linear(hidden_dim, output_dim)
```

**Purpose**: Reconstructs time series from latent representation
- **Input**: Latent vector `z`
- **Output**: Reconstructed time series `[seq_len, features]`

---

## How It Works - Step by Step

### Step 1: Data Preparation

```python
# Your Kubernetes metrics are converted to time windows
windows = generate_windows(df, features, seq_len=50, stride=1)
# Shape: [num_windows, 50, num_features]
```

**Example Features**:
- `pod_cpu_usage_cores`
- `pod_memory_usage_bytes`
- `pod_network_receive_bytes_per_sec`
- `pod_network_transmit_bytes_per_sec`
- Plus engineered features (rolling means, stds, percentage changes)

### Step 2: Encoding Process

```python
def forward(self, x):
    # x: [batch, seq_len, features]
    _, (h, _) = self.lstm(x)  # Process sequence
    h = h[-1]  # Take last hidden state
    mu = self.fc_mu(h)        # Latent mean
    logvar = self.fc_logvar(h) # Latent log variance
    return mu, logvar
```

**What happens**:
1. LSTM processes the time series window step by step
2. Captures temporal dependencies and patterns
3. Final hidden state contains compressed information
4. Projects to latent space with uncertainty (μ, σ²)

### Step 3: Latent Sampling

```python
# Reparameterization trick for VAE
std = torch.exp(0.5 * logvar)
eps = torch.randn_like(std)
z = mu + eps * std  # Sample from N(μ, σ²)
```

**Why this matters**:
- Enables gradient flow during training
- Introduces controlled randomness
- Allows model to learn diverse representations

### Step 4: Decoding Process

```python
def forward(self, z, seq_len):
    # Initialize LSTM states from latent vector
    h0 = self.fc_h(z).view(num_layers, batch, hidden_dim)
    c0 = self.fc_c(z).view(num_layers, batch, hidden_dim)
    
    # Generate sequence from zeros
    dec_in = torch.zeros(batch, seq_len, hidden_dim)
    out, _ = self.lstm(dec_in, (h0, c0))
    return self.fc_out(out)  # Project to original feature space
```

**What happens**:
1. Latent vector initializes LSTM hidden/cell states
2. LSTM generates sequence from zero inputs
3. Each timestep depends on previous states
4. Final projection reconstructs original features

---

## Anomaly Detection Process

### Training Phase

```python
def vae_loss(x, x_rec, mu, logvar):
    rec_loss = nn.functional.mse_loss(x_rec, x)  # Reconstruction error
    kl = -0.5 * torch.mean(1 + logvar - mu.pow(2) - logvar.exp())  # KL divergence
    return rec_loss + kl
```

**The model learns to**:
- Reconstruct normal patterns accurately
- Minimize reconstruction error for normal data
- Keep latent representations close to standard normal distribution

### Inference Phase

```python
def score_windows(windows, model, device):
    scores = []
    for w in windows:
        x = torch.from_numpy(w).float().unsqueeze(0).to(device)
        x_rec, mu, logvar = model(x)
        rec_err = torch.mean((x_rec - x)**2).item()  # Reconstruction error
        kl = (-0.5 * torch.sum(1 + logvar - mu.pow(2) - logvar.exp())).item()
        scores.append(rec_err + kl)  # Combined anomaly score
    return np.array(scores)
```

**Anomaly Detection Logic**:
1. **Normal Data**: Model reconstructs well → Low score
2. **Anomalous Data**: Model struggles to reconstruct → High score
3. **Threshold**: Scores above 90th percentile → Anomaly

---

## Visual Flow Diagram

```
Kubernetes Metrics
        ↓
   [Time Series Data]
        ↓
   Sliding Windows
   [50 timesteps × features]
        ↓
    ┌─────────────┐
    │ LSTM Encoder│
    │             │
    │ [μ, σ²]     │
    └─────────────┘
        ↓
   Latent Sampling
   z ~ N(μ, σ²)
        ↓
    ┌─────────────┐
    │ LSTM Decoder│
    │             │
    │ [Reconstructed]│
    └─────────────┘
        ↓
   Reconstruction Error
   MSE(original, reconstructed)
        ↓
   Anomaly Score
   (Error + KL Divergence)
        ↓
   Threshold Check
   (90th percentile)
        ↓
   🚨 Anomaly Detected
```

---

## Key Parameters

### Model Architecture
- **Sequence Length**: 50 timesteps (configurable)
- **Hidden Dimension**: Varies (optimized via Optuna)
- **Latent Dimension**: Varies (optimized via Optuna)
- **Number of Layers**: 1-3 LSTM layers

### Training Configuration
- **Loss Function**: MSE Reconstruction + KL Divergence
- **Optimizer**: Adam
- **Validation Split**: 20%
- **Hyperparameter Tuning**: Optuna with 10+ trials

### Anomaly Detection
- **Threshold**: 90th percentile (configurable in `baseline.yaml`)
- **Scoring**: Combined reconstruction error + KL divergence
- **Window Processing**: Sliding windows with stride=1

---

## Why LSTM-VAE is Effective for Kubernetes Anomaly Detection

### 1. Temporal Dependencies
- LSTM captures patterns across time (CPU spikes, memory leaks)
- Understands normal behavior sequences

### 2. Unsupervised Learning
- No need for labeled anomaly data
- Learns from normal operational patterns

### 3. Probabilistic Modeling
- VAE provides uncertainty estimates
- Handles variability in normal operations

### 4. Multi-feature Analysis
- Processes multiple metrics simultaneously
- Detects complex multi-dimensional anomalies

### 5. Real-time Capability
- Fast inference once trained
- Processes 2-hour windows efficiently

---

## Example Use Case

### Detecting a Memory Leak

**Normal Pattern**:
```
CPU: [0.1, 0.1, 0.1, 0.1, 0.1, ...]
Memory: [100MB, 100MB, 100MB, 100MB, ...]
→ LSTM-VAE reconstructs well → Low score → Normal
```

**Anomalous Pattern**:
```
CPU: [0.1, 0.1, 0.1, 0.1, 0.1, ...]
Memory: [100MB, 150MB, 200MB, 250MB, ...]  # Memory leak
→ LSTM-VAE struggles to reconstruct → High score → Anomaly!
```

---

## Implementation Details

### File Structure
```
Anomaly_Detector_backend/
├── kcad/kubernetes_anomaly/modeling/
│   └── unsupervised_model.py    # LSTM-VAE implementation
├── AnomalyzerAPI/app/services/
│   └── simulation_service.py    # Model inference
└── models/
    └── LSTMVAE.pth             # Trained model weights
```

### Key Functions
- `generate_windows()`: Creates time series windows
- `LSTMVAE.forward()`: Model forward pass
- `score_windows()`: Anomaly scoring
- `vae_loss()`: Training loss function

### Configuration Files
- `baseline.yaml`: Model thresholds and statistics
- `grid_search.yaml`: Hyperparameter search space
- `feature_list.json`: Feature definitions

---

## Conclusion

The LSTM-VAE excels at detecting subtle, time-dependent anomalies that traditional threshold-based methods might miss, making it perfect for complex Kubernetes environments where anomalies often manifest as gradual changes over time.

The model's ability to learn normal operational patterns and identify deviations makes it a powerful tool for proactive monitoring and incident prevention in containerized environments.

---

**Document prepared by**: AI Assistant  
**Last updated**: September 30, 2025  
**Project**: Accion SRE AI Anomaly Detector

