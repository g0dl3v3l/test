"""
@file config.py
@brief Central configuration for project paths, constants, and model registry.

This file defines the global configuration for the **Kubernetes Anomaly Detection (KCAD)** project.  
It provides:

- Standardized directory paths (raw, processed, reports, models, etc.)
- Global constants (e.g., historical window size, label columns)
- A central **model registry** with built-in ML and DL models
- Logging setup using Loguru

These configurations are shared across services, dataset preparation,
feature engineering, and inference pipelines to ensure consistency.

@example
    Access the processed data directory:

    ```python
    from kcad.kubernetes_anomaly import config
    data_dir = config.PROCESSED_DATA_DIR
    ```
"""


#kcad/kuberneter_anomaly/config.py
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.tree import DecisionTreeClassifier
from kcad.kubernetes_anomaly.modeling.unsupervised_model import LSTMVAE
# Load environment variables from .env file if it exists
load_dotenv()

# Paths
# --- Paths and directories ---

#: Root directory of the project, automatically resolved based on file location.
PROJ_ROOT = Path(__file__).resolve().parents[1]

#: Directory for all data files (raw, interim, processed, external).
DATA_DIR = PROJ_ROOT / "data"

#: Directory containing unmodified raw data dumps (e.g., CSVs, metrics).
RAW_DATA_DIR = DATA_DIR / "raw"

#: Directory for intermediate preprocessed artifacts (between raw and processed).
INTERIM_DATA_DIR = DATA_DIR / "interim"

#: Directory containing final cleaned and transformed datasets.
PROCESSED_DATA_DIR = DATA_DIR / "processed"

#: Directory for third-party or external reference datasets.
EXTERNAL_DATA_DIR = DATA_DIR / "external"

#: Directory for trained models and checkpoints.
MODELS_DIR = PROJ_ROOT / "models"

#: Root directory for reports and visualizations.
REPORTS_DIR = PROJ_ROOT / "reports"

#: Subdirectory for generated figures/plots.
FIGURES_DIR = REPORTS_DIR / "figures"

#: Directory containing raw real-time streaming data (e.g., from pods).
RAW_REAL_TIME_DATA_DIR = DATA_DIR / "raw_realtime"

#: Directory containing processed real-time data (after feature engineering).
PROCESSED_REAL_TIME_DATA_DIR = DATA_DIR / "processed_realtime"

# --- Data control parameters ---

#: Number of historical hours of data to use for model training and evaluation.
HISTORICAL_HOURS = 70

#: Path to configuration files containing hyperparameter grids.
GRID_FILE = PROJ_ROOT / "configs"

#: Path to best parameters file (e.g., chosen from tuning).
BEST_FILE = PROJ_ROOT / "configs"

#: Path to features list file (stores feature column names).
FEATURES_LIST = PROJ_ROOT / "configs"

#: Name(s) of label columns used in supervised tasks.
LABEL_COL_LIST = ["iso_anomaly"]

# --- Model registry ---

#: A dictionary mapping model names to their corresponding classes.
#: Includes both classical ML algorithms and custom deep-learning models.
#:
#: Example:
#:     ```python
#:     from kcad.kubernetes_anomaly.config import MODEL_REGISTRY
#:     model = MODEL_REGISTRY["LSTMVAE"](...)
#:     ```
MODEL_REGISTRY: dict[str, type] = {
    "LogisticRegression": LogisticRegression,
    "SGDClassifier": SGDClassifier,
    "DecisionTreeClassifier": DecisionTreeClassifier,
    "LSTMVAE": LSTMVAE,  # Custom deep-learning model for anomaly detection
}

# If tqdm is installed, configure loguru with tqdm.write
# https://github.com/Delgan/loguru/issues/135
try:
    from tqdm import tqdm

    logger.remove(0)
    logger.add(lambda msg: tqdm.write(msg, end=""), colorize=True)
except ModuleNotFoundError:
    pass
