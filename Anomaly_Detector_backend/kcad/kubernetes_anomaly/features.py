"""
@file features.py
@brief Feature engineering utilities for Kubernetes anomaly detection.

This module provides functions to:
  - Create statistical and temporal features from raw pod metrics.
  - Apply rolling-window transformations (mean, std).
  - Generate percent-change features to capture spikes and shifts.
  - Perform unsupervised labeling with Isolation Forest.
  - Load feature lists from configs or arguments for training pipelines.
  - Orchestrate feature engineering and labeling via CLI.

It forms the **bridge between raw metrics (dataset.py)** and the
**unsupervised models (unsupervised_model.py, train_service.py)**.

Example:
    >>> from kcad.kubernetes_anomaly import features
    >>> df, feats = features.engineer_feature(df)
    >>> df = features.unsupervised_labeling(df, feats)
"""

#kcad/kuberneter_anomaly/features.py
from pathlib import Path
from typing import List, Tuple

from loguru import logger
import numpy as np
import pandas as pd
from tqdm import tqdm
import typer

from kcad.kubernetes_anomaly.config import INTERIM_DATA_DIR, PROCESSED_DATA_DIR
from kcad.kubernetes_anomaly.dataset import (
    load_dataset_by_type,
    save_dataset,
    save_list_as_json,
    load_list_from_json
)
from kcad.kubernetes_anomaly.modeling.unsupervised_model import (
    detect_anomalies_isolation_forest,
)
import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

app = typer.Typer()

# features = [
#     "pod_cpu_usage_cores",
#     "pod_memroy_usage_bytes",
#     "pod_cpu_usage_cores_roll_std",
#     "io_event_singal_roll_std",
#     "pod_cpu_usage_cores_pct_change",
#     "pod_memory_usage_bytes_pct_change",
#     "io_event_signal_pct_change",
# ]
# features_final = [
#     "pod_cpu_usage_cores",
#     "pod_memory_usage_bytes",
#     "pod_cpu_usage_cores_roll_std",
#     "pod_memory_usage_bytes_roll_std",
#     "io_event_signal_roll_std",
#     "pod_cpu_usage_cores_pct_change",
#     "pod_memory_usage_bytes_pct_change",
#     "io_event_signal_pct_change",
# ]
# io_cols = [
#     "pod_network_receive_bytes_per_sec",
#     "pod_network_transmit_bytes_per_sec",
# ]


# app/services/transform_service.py

import pandas as pd
import numpy as np
from typing import Dict, Any

def feature_engineer_real_time_data(raw_row: Dict[str, Any]) -> Dict[str, Any]:
    # 1) Build a one‐row DataFrame
    df = pd.DataFrame([raw_row])

    # 2) Parse timestamp
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="raise")

    # 3) Cast numeric columns
    non_num = {"timestamp", "pod", "namespace", "pod_state"}
    for col in df.columns.difference(non_num):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # 4) Compute io_event_signal if any io_* cols present
    io_cols = [c for c in df.columns if c.startswith("io_")]
    if io_cols:
        df["io_event_signal"] = df[io_cols].mean(axis=1)

    # 5) Base features
    feats = [
        "pod_cpu_usage_cores",
        "pod_memory_usage_bytes",
    ]
    if io_cols:
        feats.append("io_event_signal")

    # 6) Ratio & gap features
    if "cpu_limits" in df:
        df["cpu_usage_ratio"] = df["pod_cpu_usage_cores"] / df["cpu_limits"]
        feats.append("cpu_usage_ratio")
    if "memory_limits_gb" in df:
        df["memory_usage_ratio"] = (
            df["pod_memory_usage_bytes"] / (1024**3) / df["memory_limits_gb"]
        )
        feats.append("memory_usage_ratio")
    if "cpu_requests" in df:
        df["cpu_request_gap"] = df["cpu_requests"] - df["pod_cpu_usage_cores"]
        feats.append("cpu_request_gap")
    if "memory_requests_gb" in df:
        df["memory_request_gap"] = (
            df["memory_requests_gb"] - df["pod_memory_usage_bytes"] / (1024**3)
        )
        feats.append("memory_request_gap")

    # 7) Rolling‐window std (5min window)
    roll_window = "5min"
    for col in ["pod_cpu_usage_cores"] + (["io_event_signal"] if io_cols else []):
        df[f"{col}_roll_std"] = (
            df[col]
            .rolling(roll_window)
            .std()
            .ffill()
            .fillna(0)
        )
        feats.append(f"{col}_roll_std")

    # 8) Percent change
    df["pod_cpu_usage_cores_pct_change"] = df["pod_cpu_usage_cores"].pct_change().fillna(0)
    feats.append("pod_cpu_usage_cores_pct_change")

    # 9) Select and clean
    df_feats = df[feats].copy()
    df_clean = df_feats.dropna(axis=0, how="any")
    row = df_clean.iloc[0]

    # 10) Build return struct
    feature_dict = {col: float(row[col]) for col in feats}

    return {
        "pod_id": raw_row.get("pod"),
        "timestamp": raw_row.get("timestamp"),
        "pod_state": raw_row.get("pod_state"),
        "features": feature_dict
    }




def engineer_feature(df: pd.DataFrame) ->Tuple[pd.DataFrame , List[str]]:
    """
    Generate engineered features from raw Kubernetes pod metrics.

    Processing steps:
        1. Parse and sort timestamps.
        2. Compute rolling-window statistics (mean, std) over 5min windows.
        3. Compute percent-change features for CPU, memory, and network metrics.
        4. Drop invalid rows (NaN, ±inf).
        5. Return a clean feature dataframe and the list of final feature columns.

    Args:
        df (pd.DataFrame): Input dataframe containing raw metrics
            (must include 'timestamp', 'pod', 'namespace', and resource columns).

    Returns:
        Tuple[pd.DataFrame, List[str]]:
            - Cleaned dataframe with engineered features.
            - List of feature column names (excluding timestamp, pod, namespace).

    Example:
        >>> engineered_df, features = engineer_feature(raw_df)
        >>> print(features[:5])
        ['pod_cpu_usage_cores', 'pod_memory_usage_bytes', 'pod_cpu_usage_cores_roll_mean', ...]
    """
    df = df.copy()
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='raise')
    df["_orig_pos"] = np.arange(len(df))
    

     #df['io_event_signal'] = df[io_cols].mean(axis=1)
    final_features = ['timestamp', 'pod' ,'namespace','pod_cpu_usage_cores', 'pod_memory_usage_bytes']
    df = df.set_index("timestamp").sort_index(ascending=True)
    roll_window = '5min'

    for col in ['pod_cpu_usage_cores','pod_memory_usage_bytes','pod_network_receive_bytes_per_sec','pod_network_transmit_bytes_per_sec']:
        df[f'{col}_roll_mean'] = (
            df[col]
              .rolling(roll_window)
              .mean()
              .ffill()       # replaces fillna(method='ffill')
              .fillna(0)
        )
        final_features.append(f'{col}_roll_mean')
        df[f'{col}_roll_std'] = (
            df[col]
              .rolling(roll_window)
              .std()
              .ffill()       # replaces fillna(method='ffill')
              .fillna(0)
        )
        final_features.append(f'{col}_roll_std')
    for col in ['pod_cpu_usage_cores','pod_memory_usage_bytes','pod_network_receive_bytes_per_sec','pod_network_transmit_bytes_per_sec']:
        df[f'{col}_pct_change'] = df[col].pct_change().fillna(0)
        final_features.append(f'{col}_pct_change')

    
    df = df.reset_index()\
           .sort_values("_orig_pos")\
           .drop(columns="_orig_pos")
                                                                                                                                      
    df = df[final_features].copy()
    df_clean = df.replace([np.inf, -np.inf], np.nan)
    df_clean = df_clean.dropna(axis=0, how='any').copy()
    return df_clean , final_features[3:]


def unsupervised_labeling(df: pd.DataFrame, feature_col: List[str]) -> pd.DataFrame:
    """
    Apply unsupervised anomaly detection using Isolation Forest.

    Steps:
        1. Call `detect_anomalies_isolation_forest` on the provided features.
        2. Append binary anomaly label `iso_anomaly` to the dataframe.

    Args:
        df (pd.DataFrame): Feature dataframe.
        feature_col (List[str]): Columns to use for anomaly detection.

    Returns:
        pd.DataFrame: Dataframe with an added `iso_anomaly` column.

    Example:
        >>> df_labeled = unsupervised_labeling(engineered_df, features)
        >>> df_labeled["iso_anomaly"].value_counts()
        0    950
        1     50
    """
    labled_col = detect_anomalies_isolation_forest(df, feature_cols=feature_col)
    df["iso_anomaly"] = labled_col
    return df


def load_features(features_path: str = None, additional_features: List[str] = None):
    """
    Load feature column names from JSON or arguments.

    Behavior:
        - If both `features_path` and `additional_features` are provided,
          it loads JSON features and extends with additional ones.
        - If only one source is given, uses that.
        - Raises ValueError if neither is provided.

    Args:
        features_path (str, optional): Path to JSON file with saved features.
        additional_features (List[str], optional): Extra features to append.

    Returns:
        List[str]: Final list of feature column names.

    Raises:
        ValueError: If no input provided.
        JSONLoaderError: If the JSON file is invalid.

    Example:
        >>> load_features("configs/feature_list.json", ["custom_feature"])
        ["cpu", "memory", "custom_feature"]
    """
    feature_cols = None
    try:
        if features_path and additional_features:
            feature_cols = load_list_from_json(features_path)
            feature_cols.extend(additional_features)
        elif features_path:
            feature_cols = load_list_from_json(features_path)
        elif additional_features:
            feature_cols = additional_features
        else:
            raise ValueError(
                "load_features() requires at least one of “features_path” or “additional_features”"
            )
    except Exception as e:
        logger.debug(f"Exception in load_features: {e}")
        # either re-raise or set a safe default:
        raise
    return feature_cols

@app.command()
def main(
    # ---- REPLACE DEFAULT PATHS AS APPROPRIATE ----
    latest_interm_dataset_dir: Path = INTERIM_DATA_DIR,
    output_path: Path = PROCESSED_DATA_DIR,
    # -----------------------------------------
):
    # ---- REPLACE THIS WITH YOUR OWN CODE ----

    latest_df = load_dataset_by_type("csv", latest_interm_dataset_dir)
    print(f"The lastest dataset loaded as Data Frame")
    latest_df_engineered, final_features = engineer_feature(latest_df)
    # Labeling
    latest_sudo_labeled_df = unsupervised_labeling(latest_df_engineered, final_features)
    save_dataset(latest_sudo_labeled_df, "featured-engineered-dataset", output_path)
    save_list_as_json("feature_list", final_features)
    logger.info("Generating features from dataset...")
    for i in tqdm(range(10), total=10):
        if i == 5:
            logger.info("Something happened for iteration 5.")
    logger.success("Features generation complete.")
    # -----------------------------------------


if __name__ == "__main__":
    app()
