"""
@file unsupervised_model.py
@brief Unsupervised anomaly detection models and helpers for Kubernetes metrics.

This module implements sequence-based anomaly detection using an LSTM-based 
Variational Autoencoder (LSTM-VAE), plus auxiliary functions for dataset 
preparation and classical outlier detection.

Main components:
  - **Windowing utilities**: Create sliding windows of pod-level metric time series.
  - **Dataset class**: Wrap windows into a PyTorch Dataset for reconstruction learning.
  - **LSTM-VAE model**: Encoder–decoder architecture for unsupervised anomaly detection.
  - **Training helpers**: Epoch-level training and evaluation loops with VAE loss.
  - **Anomaly detection (Isolation Forest)**: Non-deep-learning alternative baseline.

Typical workflow:
    >>> windows = generate_windows(df, features, seq_len=50)
    >>> train_w, val_w = train_val_split(windows, val_frac=0.2)
    >>> ds_train = SequenceDataset(train_w)
    >>> model = LSTMVAE(input_dim=windows.shape[-1], hidden_dim=32, latent_dim=16)
    >>> # Train with train_epoch(), validate with eval_loss()

References:
  - Kingma & Welling (2014): Auto-Encoding Variational Bayes.
  - Xu et al. (2018): Unsupervised Anomaly Detection via Variational Auto-Encoder for Time-Series Data.
"""

#kcad/kuberneter_anomaly/unsupervised_model.py.py
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset
# Step 3: Window Generation

def generate_windows(df: pd.DataFrame,
                     features: list[str],
                     seq_len: int,
                     stride: int = 1) -> np.ndarray:
    """
    Generate overlapping sliding windows of time-series features per pod.

    Each pod’s metric history is segmented into equal-length windows to 
    capture temporal dependencies for sequence models.

    Args:
        df (pd.DataFrame): Input DataFrame with columns `['pod', 'timestamp'] + features`.
        features (list[str]): Feature columns to extract.
        seq_len (int): Length of each window (number of timesteps).
        stride (int): Step size for sliding window (default = 1).

    Returns:
        np.ndarray: Array of shape [num_windows, seq_len, n_features].
    """
    windows = []
    # Ensure each pod’s data is sorted by time
    for _, pod_df in df.groupby('pod'):
        pod_data = pod_df.sort_values('timestamp')[features].to_numpy()
        n = len(pod_data)
        # Slide windows
        for start in range(0, n - seq_len + 1, stride):
            windows.append(pod_data[start : start + seq_len])
    return np.stack(windows)

# Example usage:
# seq_len = 50
# windows = generate_windows(df_norm, features_final, seq_len=50, stride=1)
# print("Pooled windows shape:", windows.shape)

# Step 4: Train / Validation Split

def train_val_split(windows: np.ndarray, 
                    val_frac: float = 0.2) -> tuple[np.ndarray, np.ndarray]:
    """
    Split time-series windows into training and validation sets.

    Args:
        windows (np.ndarray): Sequence windows of shape [N, seq_len, n_features].
        val_frac (float): Fraction of samples reserved for validation.

    Returns:
        (train_windows, val_windows): Partitioned arrays preserving temporal order.
    """
    N = len(windows)
    cut = int(N * (1 - val_frac))
    train_windows = windows[:cut]
    val_windows   = windows[cut:]
    return train_windows, val_windows

# Example usage:
# train_w, val_w = train_val_split(windows, val_frac=0.2)
# print("Train shape:", train_w.shape, "Validation shape:", val_w.shape)



# 1) SequenceDataset
class SequenceDataset(Dataset):
    """
    PyTorch Dataset wrapper for sequential windows.

    Provides `(x, target)` pairs where both are the same sequence, 
    enabling reconstruction-based training (e.g., VAE, autoencoder).

    Args:
        windows (np.ndarray): Numpy array of shape [N, seq_len, n_features].

    Returns:
        tuple(torch.Tensor, torch.Tensor): Input and target tensors of shape [seq_len, n_features].
    """
    def __init__(self, windows: np.ndarray):
        self.windows = windows.astype(np.float32)

    def __len__(self):
        return len(self.windows)

    def __getitem__(self, idx):
        x = torch.from_numpy(self.windows[idx])
        return x, x


# 2) LSTM‑VAE model with corrected decoder
class LSTMEncoder(nn.Module):
    """
    LSTM-based encoder for variational sequence embedding.

    Maps input sequences → latent distribution parameters (mu, logvar).

    Args:
        input_dim (int): Number of input features.
        hidden_dim (int): Hidden dimension of LSTM.
        latent_dim (int): Dimension of latent space.
        num_layers (int): Number of stacked LSTM layers.
    """
    def __init__(self, input_dim, hidden_dim, latent_dim, num_layers):
        super().__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True)
        self.fc_mu    = nn.Linear(hidden_dim, latent_dim)
        self.fc_logvar= nn.Linear(hidden_dim, latent_dim)

    def forward(self, x):
        # x: (B, T, F)
        _, (h, _) = self.lstm(x)
        h = h[-1]  # (B, hidden_dim)
        return self.fc_mu(h), self.fc_logvar(h)

class LSTMDecoder(nn.Module):
    """
    LSTM-based decoder for sequence reconstruction.

    Maps latent vectors back into full-length time-series windows.

    Args:
        latent_dim (int): Latent space dimensionality.
        hidden_dim (int): Hidden state dimension.
        output_dim (int): Number of features to reconstruct.
        num_layers (int): Number of LSTM layers.
    """
    def __init__(self, latent_dim, hidden_dim, output_dim, num_layers):
        super().__init__()
        self.num_layers = num_layers
        self.hidden_dim = hidden_dim
        # map z → initial hidden & cell states
        self.fc_h = nn.Linear(latent_dim, hidden_dim * num_layers)
        self.fc_c = nn.Linear(latent_dim, hidden_dim * num_layers)
        # LSTM that runs on zeros and reconstructs sequences in hidden space
        self.lstm = nn.LSTM(hidden_dim, hidden_dim, num_layers, batch_first=True)
        # final projection back to original feature dimension
        self.fc_out = nn.Linear(hidden_dim, output_dim)

    def forward(self, z, seq_len):
        B = z.size(0)
        # initialize hidden & cell: (num_layers, B, hidden_dim)
        h0 = self.fc_h(z).view(self.num_layers, B, self.hidden_dim)
        c0 = self.fc_c(z).view(self.num_layers, B, self.hidden_dim)
        # feed zeros into LSTM
        dec_in = torch.zeros(B, seq_len, self.hidden_dim, device=z.device)
        out, _ = self.lstm(dec_in, (h0, c0))       # (B, T, hidden_dim)
        return self.fc_out(out)                   # (B, T, output_dim)



class LSTMVAE(nn.Module):
    """
    LSTM Variational Autoencoder for unsupervised anomaly detection.

    - Encoder: Extracts latent distribution parameters from sequences.
    - Decoder: Reconstructs sequences from latent codes.
    - Supports deterministic or stochastic reconstructions.
    - Useful for reconstruction-error-based anomaly scoring.

    Args:
        input_dim (int): Number of features in each timestep.
        hidden_dim (int): Hidden dimension for encoder/decoder LSTMs.
        latent_dim (int): Latent representation dimension.
        num_layers (int): Number of LSTM layers.
    """
    def __init__(self, input_dim, hidden_dim, latent_dim, num_layers=1):
        super().__init__()
        self.encoder = LSTMEncoder(input_dim, hidden_dim, latent_dim, num_layers)
        self.decoder = LSTMDecoder(latent_dim, hidden_dim, input_dim, num_layers)

    def forward(self, x: torch.Tensor):
        """
        Forward pass through encoder and decoder.

        Args:
            x (torch.Tensor): Input batch of shape [B, T, F].

        Returns:
            tuple:
              - x_rec (torch.Tensor): Reconstructed sequences [B, T, F].
              - mu (torch.Tensor): Latent mean [B, latent_dim].
              - logvar (torch.Tensor): Latent log-variance [B, latent_dim].
        """
        mu, logvar = self.encoder(x)
        std = torch.exp(0.5 * logvar)
        eps = torch.randn_like(std)
        z = mu + eps * std
        x_rec = self.decoder(z, x.size(1))
        return x_rec, mu, logvar

    def reconstruct_sequence(
        self,
        window: np.ndarray,
        device: torch.device,
        deterministic: bool = True,
    ) -> np.ndarray:
        """
        Reconstruct a single sequence window using the trained model.

        Args:
            window (np.ndarray): Input window [seq_len, input_dim].
            device (torch.device): Target device (CPU or CUDA).
            deterministic (bool): If True, use z=mu (no sampling).
                                  If False, sample z ~ N(mu, sigma²).

        Returns:
            np.ndarray: Reconstructed sequence [seq_len, input_dim].
        """
        if not isinstance(window, np.ndarray):
            raise ValueError("window must be a numpy.ndarray")
        if window.ndim != 2:
            raise ValueError(f"window must have shape [seq_len, input_dim], got {window.shape}")

        seq_len, in_dim = window.shape
        expected_out = getattr(self.decoder.fc_out, "out_features", None)
        if expected_out is not None and in_dim != expected_out:
            raise ValueError(
                f"window input_dim ({in_dim}) does not match model output_dim ({expected_out})"
            )

        self.eval()
        with torch.no_grad():
            x = torch.from_numpy(window.astype(np.float32)).unsqueeze(0).to(device)  # [1, T, F]
            mu, logvar = self.encoder(x)                                            # [1, L], [1, L]
            if deterministic:
                z = mu
            else:
                std = torch.exp(0.5 * logvar)
                eps = torch.randn_like(std)
                z = mu + eps * std
            x_rec = self.decoder(z, seq_len)                                        # [1, T, F]
            return x_rec.squeeze(0).cpu().numpy()

    def reconstruct_error_per_feature(
        self,
        window: np.ndarray,
        device: torch.device,
    ) -> np.ndarray:
        """
        Compute mean squared reconstruction error per feature.

        Args:
            window (np.ndarray): Input window [seq_len, input_dim].
            device (torch.device): Device for computation.

        Returns:
            np.ndarray: Feature-wise average squared error [input_dim].
        """
        self.eval()
        with torch.no_grad():
            x = torch.from_numpy(window.astype(np.float32)).unsqueeze(0).to(device)
            x_rec, _, _ = self.forward(x)
            # x_rec: [1, seq_len, input_dim]
            sq_err = (x_rec - x).pow(2).squeeze(0)  # [seq_len, input_dim]
            per_feat_err = sq_err.mean(dim=0).cpu().numpy()  # [input_dim]
        return per_feat_err


# 3) Training & evaluation helpers
def vae_loss(x, x_rec, mu, logvar):
    """
    VAE loss = reconstruction MSE + KL divergence regularization.

    Args:
        x (torch.Tensor): Original input batch.
        x_rec (torch.Tensor): Reconstructed batch.
        mu (torch.Tensor): Latent mean.
        logvar (torch.Tensor): Latent log-variance.

    Returns:
        torch.Tensor: Scalar training loss.
    """
    rec_loss = nn.functional.mse_loss(x_rec, x, reduction="mean")
    kl = -0.5 * torch.mean(1 + logvar - mu.pow(2) - logvar.exp())
    return rec_loss + kl

def train_epoch(model, loader, optimizer, device):
    """
    Train the LSTM-VAE for one epoch.

    Args:
        model (nn.Module): LSTMVAE instance.
        loader (DataLoader): Training DataLoader.
        optimizer (torch.optim.Optimizer): Optimizer instance.
        device (torch.device): CPU or CUDA device.

    Returns:
        float: Average training loss.
    """
    model.train()
    total_loss = 0.0
    for x, _ in loader:
        x = x.to(device)
        x_rec, mu, logvar = model(x)
        loss = vae_loss(x, x_rec, mu, logvar)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        total_loss += loss.item() * x.size(0)
    return total_loss / len(loader.dataset)

def eval_loss(model, loader, device):
    """
    Evaluate the LSTM-VAE on a validation set.

    Args:
        model (nn.Module): Trained LSTMVAE instance.
        loader (DataLoader): Validation DataLoader.
        device (torch.device): Device for computation.

    Returns:
        float: Average validation loss.
    """
    model.eval()
    total_loss = 0.0
    with torch.no_grad():
        for x, _ in loader:
            x = x.to(device)
            x_rec, mu, logvar = model(x)
            loss = vae_loss(x, x_rec, mu, logvar)
            total_loss += loss.item() * x.size(0)
    return total_loss / len(loader.dataset)


def detect_anomalies_isolation_forest(
    df: pd.DataFrame,
    feature_cols: list[str] = None,
    contamination: float = 0.02,
    n_estimators: int = 500,
    max_samples: float | int = "auto",
    max_features: float | int = 0.5,
) -> pd.Series:
    """
    Apply multivariate Isolation Forest to detect anomalies.

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame, one row per observation.
    feature_cols : list[str], optional
        Columns to use as features. Defaults to all numeric columns.
    contamination : float
        Expected proportion of outliers in the data.
    n_estimators : int
        Number of trees in the forest.
    max_samples : float or int
        Number of samples to draw from X to train each tree:
        if float, it’s a fraction of the total; if int, it’s the absolute number;
        if "auto", then max_samples = n_samples.
    max_features : float or int
        Number of features to draw from X to train each split:
        if float, fraction of total features; if int, absolute number.

    Returns
    -------
    pd.Series
        Binary series (1 = anomaly, 0 = normal), indexed same as `df`.
    """
    # 1) Select features
    if feature_cols is None:
        feature_cols = df.select_dtypes(include="number").columns.tolist()

    X = df[feature_cols].values

    # 2) Scale
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # 3) Fit
    model = IsolationForest(
        contamination=contamination,
        n_estimators=n_estimators,
        max_samples=max_samples,
        max_features=max_features,
        random_state=42,
    )
    preds = model.fit_predict(X_scaled)

    # 4) Convert to 0/1
    anomalies = (preds == -1).astype(int)

    # 5) Return as Series aligned to df
    return pd.Series(anomalies, index=df.index)
