"""
@file dataset.py
@brief Data ingestion, preprocessing, and persistence utilities for Kubernetes anomaly detection.

This module provides utilities for:
  - Downloading and listing files from S3 buckets.
  - Saving and loading JSON configuration lists.
  - Converting raw metric data into wide tabular format for ML.
  - Normalizing values and performing per-pod z-score scaling.
  - Preparing time-windowed sequences with metadata for deep learning.
  - Loading historical and real-time datasets from parquet/CSV.
  - Saving processed datasets with timestamped filenames.
  - Running a Typer-based CLI for end-to-end preprocessing.

The functions here form the backbone of the **data engineering pipeline** for the anomaly detection system.
They are used both by developers (as importable functions) and by DevOps/Data Scientists (via the CLI).

Example:
    >>> from kcad.kubernetes_anomaly import dataset
    >>> df = dataset.load_file_by_type("parquet", "/data/raw")
    >>> df_wide = dataset.convert_to_wide(df, ["timestamp", "pod", "namespace"])
    >>> dataset.save_dataset(df_wide, "interm-dataset", "/data/interim")
"""

#kcad/kuberneter_anomaly/config.py
from pathlib import Path

from loguru import logger
from tqdm import tqdm
import typer
import numpy as np
import pandas as pd
import os
import fastparquet
from kcad.kubernetes_anomaly.config import INTERIM_DATA_DIR, EXTERNAL_DATA_DIR,HISTORICAL_HOURS,FEATURES_LIST
import time
from datetime import datetime , timedelta
from typing import Literal, Callable , Any, List,Union
import torch
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from scipy.stats import genpareto
import logging
from pathlib import Path
import json
app = typer.Typer()

class EmptyDirectoryError(Exception):
    pass

class EmptyListError(Exception):
    pass


import json
from pathlib import Path
from typing import Any, List, Union



def down_s3_bucket(bucket: str, keys: list[str], raw_data_dir: Path = EXTERNAL_DATA_DIR) -> None:
    """
    Download a list of S3 object keys into the specified local directory.

    Args:
        bucket (str): Name of the S3 bucket.
        keys (list[str]): List of object keys (paths inside the bucket).
        raw_data_dir (Path): Destination directory for downloads.

    Raises:
        RuntimeError: If a download fails due to AWS errors.

    Example:
        >>> down_s3_bucket("my-bucket", ["raw/data1.parquet", "raw/data2.parquet"])
    """
    raw_data_dir.mkdir(parents=True, exist_ok=True)
    s3 = boto3.client("s3")  # picks up shared credentials file
    for key in keys:
        dest = raw_data_dir / Path(key).name
        try:
            s3.download_file(bucket, key, str(dest))
        except (BotoCoreError, ClientError) as e:
            raise RuntimeError(f"Failed to download {key}: {e}")


def list_s3_keys(bucket: str, prefix: str) -> List[str]:
    """
    List all object keys under a given S3 prefix.

    Args:
        bucket (str): Name of the S3 bucket.
        prefix (str): Prefix path inside the bucket.

    Returns:
        List[str]: List of object keys.

    Example:
        >>> list_s3_keys("my-bucket", "raw/")
        ["raw/file1.parquet", "raw/file2.parquet"]
    """
    s3 = boto3.client("s3")
    paginator = s3.get_paginator("list_objects_v2")
    keys: List[str] = []

    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        # If there are no objects under that prefix, 'Contents' may be missing
        for obj in page.get("Contents", []):
            key = obj["Key"]
            keys.append(key)
    return keys
def save_list_as_json(
    name: str ,
    data: List[Any],
    file_dir: str = FEATURES_LIST,
    indent: int = 2,
) -> None:
    """
    Save a Python list as a JSON file under the given name.

    Args:
        name (str): Base filename (without extension).
        data (List[Any]): List of data to persist.
        file_dir (str): Directory path for saving.
        indent (int): JSON indentation.

    Example:
        >>> save_list_as_json("selected_features", ["cpu", "memory"])
        # Creates configs/selected_features.json
    """
    filepath = os.path.join(file_dir , f'{name}.json')
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)



# Configure module‐level logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

handler = logging.StreamHandler()
handler.setLevel(logging.DEBUG)
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))

logger.addHandler(handler)
logger.propagate = False  # prevent double‑printing if the root logger also has handlers
class JSONLoaderError(Exception):
    """Custom exception for JSON loading errors."""
    pass

def load_list_from_json(filepath: Union[str, Path]) -> List[Any]:
    """
    Load a list from a JSON file.

    Args:
        filepath (Union[str, Path]): Path to the JSON file.

    Returns:
        List[Any]: Parsed list content.

    Raises:
        FileNotFoundError: If file does not exist.
        JSONLoaderError: If the JSON is invalid.
        ValueError: If the JSON root is not a list.

    Example JSON:
        ["cpu_usage", "memory_usage", "disk_io"]
    """
    logger.debug("Starting load_list_from_json with filepath: %s", filepath)
    path = Path(filepath)
    logger.debug("Resolved Path object: %s", path)

    if not path.exists():
        logger.debug("Path does not exist: %s", path)
        raise FileNotFoundError(f"JSON file not found: {path}")

    try:
        logger.debug("Attempting to open file: %s", path)
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            logger.debug("Successfully loaded JSON data: %r", data)
    except PermissionError as e:
        logger.debug("PermissionError accessing file %s: %s", path, e, exc_info=True)
        raise
    except json.JSONDecodeError as e:
        logger.debug("JSONDecodeError for file %s: %s", path, e, exc_info=True)
        raise JSONLoaderError(f"Invalid JSON in file: {path}") from e

    if not isinstance(data, list):
        logger.debug("JSON content is not a list (got %s): %r", type(data), data)
        raise ValueError(f"Expected a list in JSON file, but got {type(data)}")

    logger.debug("Returning list of length %d", len(data))
    return data


def convert_to_wide(df_all:pd.DataFrame,label_cols:list[str])-> pd.DataFrame:
    """
    Convert a long-format metrics dataframe into wide format.

    Steps:
        1. Pivot metric values wide by `metric_key`.
        2. Deduplicate and merge labels back.
        3. Sort rows by timestamp.

    Args:
        df_all (pd.DataFrame): Input long-format dataframe with 'metric_key' and 'value'.
        label_cols (list[str]): Label columns to preserve (e.g., ["timestamp", "pod", "namespace"]).

    Returns:
        pd.DataFrame: Wide-format dataframe.

    Example:
        >>> df_wide = convert_to_wide(df, ["timestamp", "pod"])
    """
    # 1. Pivot metrics wide
    wide = (
        df_all
        .pivot(
            index=["timestamp", "pod"],
            columns="metric_key",
            values="value"
        )
        .reset_index()
    )

    # 2. Extract and dedupe all labels
    labels = (
        df_all[label_cols]
        .drop_duplicates(subset=["timestamp", "pod"])
        .reset_index(drop=True)
    )

    # 3. Merge labels back in
    wide_with_labels = wide.merge(
        labels,
        on=["timestamp", "pod"],
        how="left"
    )

    # 4. Sort by timestamp
    wide_with_labels = wide_with_labels.sort_values("timestamp", ascending=True).reset_index(drop=True)
    #wide_with_labels.dropna(inplace=True)
    print(wide_with_labels)
    return wide_with_labels


def normalize_value(df: pd.DataFrame, method:Literal['zscore', 'minmax'] == 'zscore')->pd.DataFrame:
    """
    Normalize the 'value' column of a dataframe.

    Args:
        df (pd.DataFrame): Input dataframe with column 'value'.
        method (str): Normalization method: 'zscore' (default) or 'minmax'.

    Returns:
        pd.DataFrame: Dataframe with normalized values.

    Example:
        >>> df = normalize_value(df, method="minmax")
    """

    if method == 'zscore':
        mean = df['value'].mean()
        std = df['value'].std()
        df['value'] = (df['value'] - mean)/std

    elif method == 'minmax':
        min_val = df['value'].min()
        max_val = df['value'].max()
        df['value'] = (df['value'] - min_val)/(max_val - min_val)
    else:
        raise ValueError("Method must be 'zscore' or 'minmax'")
        
    return df


def per_pod_zscore_normalization(df: pd.DataFrame,
                                 features: list[str],
                                 ddof: int = 0) -> pd.DataFrame:
    """
    Apply per-pod z-score normalization to selected features.

    Notes:
        - Each pod is normalized independently.
        - Zero or NaN std is treated as 1 to avoid division errors.

    Args:
        df (pd.DataFrame): Input dataframe with a 'pod' column.
        features (list[str]): Features to normalize.
        ddof (int): Delta degrees of freedom for std (default=0).

    Returns:
        pd.DataFrame: Normalized dataframe.
    """
    df_norm = df.copy()
    grouped = df_norm.groupby('pod')[features]
    means   = grouped.transform('mean')
    stds    = grouped.transform(lambda x: x.std(ddof=ddof))

    # Replace any 0 or NaN std with 1
    stds = stds.replace(0, 1).fillna(1)

    df_norm[features] = (df_norm[features] - means) / stds
    return df_norm




def load_historical_data(file_type:str , file_dir:str =None, historical_hours :int = HISTORICAL_HOURS,all_parquet_files:List[str] = None) -> list[str]:
    """
    Load historical files of a given type (e.g., parquet).

    Args:
        file_type (str): File extension (e.g., 'parquet').
        file_dir (str): Directory to search.
        historical_hours (int): Number of hours of history to include.
        all_parquet_files (List[str]): Optional pre-supplied file list.

    Returns:
        list[str]: List of filenames meeting criteria.

    Raises:
        EmptyDirectoryError: If no files exist.
        ValueError: If requested hours exceed available span.
    """
    if all_parquet_files is None:
        all_parquet_files = [f for f in os.listdir(file_dir) if f.endswith(f'.{file_type}')]

    file_info = []
    for file in all_parquet_files:
        try:
            timestamp_str = file.split('_')[-2] + "_" + file.split('_')[-1].replace(f'.{file_type}','')
            file_time = datetime.strptime(timestamp_str , "%Y-%m-%d_%H-%M-%S")
            file_info.append((file,file_time))
        except Exception as e:
            print(f"Skinpping file {file} : Timestamp parse error : {e}")

    if not file_info:
        raise EmptyDirectoryError(f'There are no files of file type {file_type}')

    file_info.sort(key=lambda x: x[1] , reverse=True)
    filtered_files = []
    #Determine the cutoff using latest file's timestamp 
    try:
        latest_time = file_info[0][1]
        oldest_time = file_info[-1][1]
    except Exception as e:
        print(f'the error is in the oldest_time {e}')

    avaliable_time = (latest_time - oldest_time).total_seconds()/3600

    if historical_hours> avaliable_time:
        raise ValueError(
            f"Requested historical_hours({historical_hours}h)"
            f"exceeds the current data span ({avaliable_time:.2f}h from "
            f"{oldest_time.isoformat()} to {latest_time.isoformat()})"
        )
    if historical_hours is not None:
        cuttoff  = latest_time - timedelta(hours=historical_hours)
        filtered_files = [f[0] for f in file_info if f[1] >= cuttoff]
    #print(f'the filterend files are {filtered_files}')
    return filtered_files

def get_base_pod_name(pod_id: str) -> str:
    """
    Strip Kubernetes pod ID suffixes to get the base service name.

    Logic:
        - If the 3rd-from-last part looks like 'v[0-9]+', remove last 3 parts.
        - Else remove last 2 parts.

    Args:
        pod_id (str): Full pod identifier.

    Returns:
        str: Base pod name.

    Example:
        >>> get_base_pod_name("myservice-v1-7f9c7db8f9-xkpqt")
        "myservice"
    """
    parts = pod_id.split("-")
    if len(parts) >= 3 and parts[-3].startswith("v") and parts[-3][1:].isdigit():
        return "-".join(parts[:-3])
    elif len(parts) >= 2:
        return "-".join(parts[:-2])
    else:
        return pod_id


def generate_windows_with_meta(
    df: pd.DataFrame,
    features: list[str],
    seq_len: int,
    stride: int = 1,
):
    """
    Generate sliding windows of sequential data with metadata.

    Args:
        df (pd.DataFrame): Input dataframe with 'pod' and feature columns.
        features (list[str]): Features to extract into windows.
        seq_len (int): Sequence length.
        stride (int): Step size between windows.

    Returns:
        Tuple[np.ndarray, list[dict]]:
            - Windows as shape (n, seq_len, num_features).
            - Metadata per window: pod ID, start/end time, per-timestep timestamps.

    Example Metadata:
        {
            "pod": "myservice",
            "start_time": "2025-08-01T10:00:00Z",
            "end_time": "2025-08-01T10:04:00Z",
            "timestamps": [...]
        }
    """
    df = df.copy()

    # Normalize timestamp dtype and ensure UTC
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"])

    # Ensure we have base_pod to group by
    if "base_pod" not in df.columns:
        df["base_pod"] = df["pod"].astype(str).map(get_base_pod_name)

    arrs, metas = [], []

    # IMPORTANT: sort first, then group by base_pod
    df = df.sort_values(["base_pod", "timestamp"]).reset_index(drop=True)

    for base_pod, sub in df.groupby("base_pod", sort=False):
        # Keep sub strictly time-ordered
        sub = sub.sort_values("timestamp").reset_index(drop=True)

        X = sub[features].to_numpy(dtype=float)
        T = sub["timestamp"].to_numpy()
        n = len(sub)
        if n < seq_len:
            continue

        for i in range(0, n - seq_len + 1, stride):
            arrs.append(X[i:i+seq_len])
            metas.append({
                "pod":        base_pod,                 # base id used downstream in registry
                "start_time": T[i],
                "end_time":   T[i+seq_len-1],
                "timestamps": T[i:i+seq_len].tolist(),  # per-window slice (CRUCIAL)
            })

    if not arrs:
        return np.empty((0, seq_len, len(features)), dtype=float), []

    return np.stack(arrs, axis=0), metas

def score_windows(windows: np.ndarray,
                  model: torch.nn.Module,
                  device: torch.device):
    """
    Compute anomaly scores for time windows using a VAE model.

    The score = reconstruction error + KL divergence.

    Args:
        windows (np.ndarray): Input time windows (N, seq_len, features).
        model (torch.nn.Module): Trained LSTMVAE model.
        device (torch.device): Torch device.

    Returns:
        np.ndarray: Anomaly scores per window.
    """
    model.eval()
    scores = []
    with torch.no_grad():
        for w in windows:
            x = torch.from_numpy(w).float().unsqueeze(0).to(device)
            x_rec, mu, logvar = model(x)
            rec_err = torch.mean((x_rec - x)**2).item()
            kl      = (-0.5 * torch.sum(1 + logvar - mu.pow(2) - logvar.exp())).item()
            scores.append(rec_err + kl)
    return np.array(scores)

def load_node_metrics_praquet(file_path:str) ->pd.DataFrame:
    """
    Load a parquet file of node metrics into a dataframe.

    Args:
        file_path (str): Path to parquet file.

    Returns:
        pd.DataFrame: Parsed dataframe with 'timestamp', 'value', 'pod'.

    Raises:
        Exception: If parsing fails.
    """
    try:
        pf = fastparquet.ParquetFile(file_path)
        df = pf.to_pandas()
        df['timestamp'] = pd.to_datetime(df['timestamp'] , errors='coerce').dt.tz_localize(None)
        df['value'] = pd.to_numeric(df['value'],errors='coerce')
        df['instance_id'] = df['pod']
        df.dropna(subset=['timestamp','value'], inplace=True)
    except Exception as e:
        print('[ERROR] unable to load parquet file')
        print(f'{e}')

    return df

def load_files_by_type_realtime(file_type:str , file_dir:str):
    """
    Load multiple real-time data files of a given type into dataframes.

    Args:
        file_type (str): File extension.
        file_dir (str): Directory path.

    Returns:
        tuple[list[pd.DataFrame], list[str]]: Dataframes + file timestamps.
    """
    file_dir_path = Path(file_dir)
    file_names = [f for f in os.listdir(file_dir_path) if f.endswith(f'.{file_type}')]
    dfs = []
    file_date_time = [f.split('_')[-2]+'_'+f.split('_')[-1].replace(f'.{file_type}' , '') for f in file_names]
    pbar = tqdm(
    file_names,
    total=len(file_names),
    unit="file"
    )   
    for fname in pbar:
        pbar.set_description(f"processing file: {fname}")
        path = os.path.join(file_dir,fname)
        try:
            df = load_node_metrics_praquet(path)
            print(df)
            #df = normalize_value(df, method='zscore')
            df = df.sort_values("timestamp", ascending=True).reset_index(drop=True)
            dfs.append(df)
        except Exception as e:
            print(f"[ERROR] processing {fname}: {e}")
            continue    
    return (dfs,file_date_time)    
def load_file_by_type(file_type:str , file_dir:str,recent_hours:int =HISTORICAL_HOURS) -> pd.DataFrame:
    """
    Load recent historical files into a single dataframe.

    Args:
        file_type (str): File extension.
        file_dir (str): Directory to read.
        recent_hours (int): Time window for filtering.

    Returns:
        pd.DataFrame: Concatenated and sorted dataset.
    """
    file_names = []
    try:
        file_names = load_historical_data(file_type , file_dir,historical_hours=recent_hours)
    except Exception as e:
        print(f"[ERROR] in load_historical_data: {e}")
        return pd.DataFrame()
    dfs = []
    pbar = tqdm(
    file_names,
    total=len(file_names),
    unit="file"
    )   
    for fname in pbar:
        pbar.set_description(f"processing file: {fname}")
        path = os.path.join(file_dir,fname)
        try:
            df = load_node_metrics_praquet(path)
            # df = normalize_value(df, method='zscore')     # do not normalize before feature engineering
            dfs.append(df)
        except Exception as e:
            print(f"[ERROR] processing {fname}: {e}")
            continue

    if dfs:
        df = pd.concat(dfs, ignore_index=True)
        df = df.sort_values("timestamp", ascending=False).reset_index(drop=True)
        return df
       
    else:
        print("No files processed.")
    
    return dfs    

def load_realtime_data():
    pass

def save_dataset(df :pd.DataFrame,file_name:str,file_dir:str):
    """
    Save dataframe as CSV with timestamped filename.

    Args:
        df (pd.DataFrame): Dataset to save.
        file_name (str): Base name.
        file_dir (str): Target directory.

    Returns:
        str: Full file path of saved dataset.
    """
    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    filename = f"{file_name}_{timestamp}.csv"
    path = os.path.join(file_dir,filename)
    df.to_csv(path)
    return path

def save_dataset_realtime(df :pd.DataFrame,file_name:str,timestamp,file_dir:str):
    """
    Save dataframe as CSV with timestamped filename.

    Args:
        df (pd.DataFrame): Dataset to save.
        file_name (str): Base name.
        file_dir (str): Target directory.

    Returns:
        str: Full file path of saved dataset.
    """
    filename = f"{file_name}_{timestamp}.csv"
    path = os.path.join(file_dir,filename)
    df.to_csv(path)
    return path


def load_latest_file(type:str , file_dir:str) -> str:
    """
    Get the most recent file of a given type in a directory.

    Args:
        type (str): File extension (only 'csv' supported).
        file_dir (str): Directory path.

    Returns:
        str: Latest filename.
    """
    all_files = [f for f in os.listdir(file_dir) if f.endswith('.csv')]
    if all_files is None:
        raise Exception(f'There exists no files of typs {type}')
    file_info = []
    for file in all_files:
        file_timestamp = file.split('_')[-2]+'_'+file.split('_')[-1].replace('.csv' , '')
        file_timestamp = datetime.strptime(file_timestamp , "%Y-%m-%d_%H-%M-%S")
        file_info.append((file , file_timestamp))
    
    file_info.sort(key= lambda x: x[1] , reverse=True)
    print(file_info)
    return file_info[0][0]

def load_dataset_by_type(type:str,file_dir:str):
    """
    Load the latest dataset of a given type.

    Args:
        type (str): File type ('csv' only).
        file_dir (str): Directory path.

    Returns:
        pd.DataFrame: Loaded dataframe.
    """
    if type == 'csv':
        latest_csv_dataset = load_latest_file(type , file_dir)
        print(f"The file loaded is {latest_csv_dataset}")
        path = os.path.join(file_dir , latest_csv_dataset)
        df_csv = pd.read_csv(path)
        return df_csv
    else:
        raise ValueError(f'Unknow file type {type}')

        
@app.command()
def main(
    # ---- REPLACE DEFAULT PATHS AS APPROPRIATE ----
    raw_data_dir: Path = EXTERNAL_DATA_DIR,
    interm_data_dir: Path = INTERIM_DATA_DIR,

    # store the current raw dataset 
    # ----------------------------------------------
):
    # ---- REPLACE THIS WITH YOUR OWN CODE ----
    
    df = load_file_by_type('parquet' ,raw_data_dir)
    label_cols =['timestamp','pod','namespace']
    df_wide = convert_to_wide(df, label_cols)
    save_dataset(df_wide,'interm-dataset',interm_data_dir)
    #print(df)
    

    logger.info("Processing dataset...")
    for i in tqdm(range(10), total=10):
        if i == 5:
            logger.info("Something happened for iteration 5.")
    logger.success("Processing dataset complete.")
    # -----------------------------------------


if __name__ == "__main__":
    app()
