
# Standard library imports
import os
import time
import tracemalloc
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal,Tuple

# Third‑party imports
import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader
import yaml
import optuna
import typer
from joblib import dump, load
from loguru import logger
from sklearn.metrics import accuracy_score, average_precision_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, LeaveOneGroupOut, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from tqdm.auto import tqdm
from tqdm_joblib import tqdm_joblib

# Local application imports
from kcad.kubernetes_anomaly.config import (
    BEST_FILE,
    FEATURES_LIST,
    GRID_FILE,
    LABEL_COL_LIST,
    MODEL_REGISTRY,
    MODELS_DIR,
    PROCESSED_DATA_DIR,
)
from kcad.kubernetes_anomaly.dataset import load_dataset_by_type, load_list_from_json
from kcad.kubernetes_anomaly.modeling.unsupervised_model import (
    LSTMVAE,
    generate_windows,
    train_epoch,
    eval_loss,
    train_val_split,
    SequenceDataset
)

def load_and_filter_grids(
    model_names: list[str] | None = None,
    registry: dict[str, type] = MODEL_REGISTRY,
    grid_file: str = GRID_FILE,
) -> dict[str, list[dict]]:
    """
    Loads all entries from grid_path, identifies entries whose model_name
    isn't in registry, and raises an error listing those missing names.
    Then returns a dict mapping each selected model_name -> its list of param-grids.
    If model_names is provided, we only keep the intersection of model_names and
    the available entries; any requested names not found in YAML are reported.
    """
    # 1) load everything
    grid_path = os.path.join(grid_file, "grid_search.yaml")
    with open(grid_path, "r") as f:
        entries = yaml.safe_load(f)

    # 2) identify unknown entries
    yaml_names = {e.get("model_name") for e in entries}
    registry_names = set(registry)
    unknown_in_yaml = yaml_names - registry_names
    if unknown_in_yaml:
        raise ValueError(f"Found entries for unregistered models: {sorted(unknown_in_yaml)}")

    # 3) collect entries by name
    available = yaml_names & registry_names

    # 4) determine which to run
    if model_names is None:
        selected = available
    else:
        requested = set(model_names)
        missing_in_yaml = requested - yaml_names
        missing_in_registry = requested - registry_names
        errors = []
        if missing_in_yaml:
            errors.append(f"Not in grid file: {sorted(missing_in_yaml)}")
        if missing_in_registry:
            errors.append(f"Not in registry: {sorted(missing_in_registry)}")
        if errors:
            raise ValueError("; ".join(errors))
        selected = requested

    # 5) build the per-model grids
    grids: dict[str, list[dict]] = {}
    for name in sorted(selected):
        sub = [
            {k: v for k, v in e.items() if k != "model_name"}
            for e in entries
            if e["model_name"] == name
        ]
        if not sub:
            raise ValueError(f"No grid entries for selected model: {name}")
        grids[name] = sub

    return grids


def log_performance(name: str = "function"):
    """
    Decorator to measure execution time and peak memory usage.
    Returns (result, perf_dict).
    """

    def decorator(func):
        def wrapper(*args, **kwargs):
            tracemalloc.start()
            start_time = time.perf_counter()
            result = func(*args, **kwargs)
            end_time = time.perf_counter()
            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            perf = {
                "method": name,
                "execution_time_sec": round(end_time - start_time, 4),
                "peak_memory_MB": round(peak / 1024 / 1024, 4),
            }
            return result, perf

        return wrapper

    return decorator


# ----------------------------------------------------------------------------
# Load saved best hyperparameters and instantiate models
# ----------------------------------------------------------------------------


def load_model_params(
    model_names: list[str] | None = None,
    registry: dict[str, type] = MODEL_REGISTRY,
    params_dir: Path = BEST_FILE,
) -> dict[str, dict]:
    """
    Reads best_params.yaml, validates model names, and returns a dict:
      { model_name: params_dict }
    """

    params_path = os.path.join(params_dir, "best_params.yaml")
    with open(params_path, "r") as f:
        all_params = yaml.safe_load(f) or {}

    yaml_names = set(all_params)
    registry_names = set(registry)

    # unknown entries in YAML
    unknown = yaml_names - registry_names
    if unknown:
        raise ValueError(f"Found entries for unregistered models: {sorted(unknown)}")

    # select models
    if model_names is None:
        selected = yaml_names
    else:
        requested = set(model_names)
        missing_yaml = requested - yaml_names
        missing_reg = requested - registry_names
        errors = []
        if missing_yaml:
            errors.append(f"Not in params file: {sorted(missing_yaml)}")
        if missing_reg:
            errors.append(f"Not in registry: {sorted(missing_reg)}")
        if errors:
            raise ValueError("; ".join(errors))
        selected = requested

    # return only selected params
    return {name: all_params[name] for name in selected}


# ----------------------------------------------------------------------------
# Metric evaluation helper
# ----------------------------------------------------------------------------


def evaluate_metrics(y_true, y_scores, y_pred):
    if len(np.unique(y_true)) < 2:
        return np.nan, np.nan, accuracy_score(y_true, y_pred)
    roc = roc_auc_score(y_true, y_scores)
    ap = average_precision_score(y_true, y_scores)
    acc = accuracy_score(y_true, y_pred)
    return roc, ap, acc


# ----------------------------------------------------------------------------
# Single-model train & evaluate on one train/test split
# ----------------------------------------------------------------------------


def train_and_evaluate(
    model_name: str, clf, X_train, y_train, X_test, y_test, experiment_name: str, test_instance
) -> dict:
    """
    Fits clf on (X_train, y_train), evaluates on train & test,
    returns a dict of results.
    """
    try:
        # fit model
        clf.fit(X_train, y_train)

        # test set
        y_test_pred = clf.predict(X_test)
        if hasattr(clf, "predict_proba"):
            y_test_scores = clf.predict_proba(X_test)[:, 1]
        else:
            y_test_scores = clf.decision_function(X_test)
        test_roc, test_ap, test_acc = evaluate_metrics(y_test, y_test_scores, y_test_pred)

        # train set
        y_train_pred = clf.predict(X_train)
        if hasattr(clf, "predict_proba"):
            y_train_scores = clf.predict_proba(X_train)[:, 1]
        else:
            y_train_scores = clf.decision_function(X_train)
        train_roc, train_ap, train_acc = evaluate_metrics(y_train, y_train_scores, y_train_pred)

        result = {
            "Experiment": experiment_name,
            "Validation": "Hierarchical",
            "Model": model_name,
            "Test_Instance": test_instance,
            "Train_ROC_AUC": round(train_roc, 3),
            "Train_Avg_Precision": round(train_ap, 3),
            "Train_Accuracy": round(train_acc, 3),
            "Test_ROC_AUC": round(test_roc, 3),
            "Test_Avg_Precision": round(test_ap, 3),
            "Test_Accuracy": round(test_acc, 3),
        }
    except Exception as e:
        result = {
            "Experiment": experiment_name,
            "Validation": "Hierarchical",
            "Model": model_name,
            "Test_Instance": test_instance,
            "Train_ROC_AUC": np.nan,
            "Train_Avg_Precision": np.nan,
            "Train_Accuracy": np.nan,
            "Test_ROC_AUC": np.nan,
            "Test_Avg_Precision": np.nan,
            "Test_Accuracy": np.nan,
            "method": model_name,
            "execution_time_sec": np.nan,
            "peak_memory_MB": np.nan,
            "error": str(e),
        }
    return result


# ----------------------------------------------------------------------------
# Orchestrator: LOOG CV for each model, performance logging, final model saving
# ----------------------------------------------------------------------------





def run_model_training(
    df: pd.DataFrame,
    feature_cols: list[str],
    label_cols: list[str],
    experiment_name: str,
    model_names: list[str] | None = None,
    models_dir: str = MODELS_DIR,
) -> pd.DataFrame:
    """
    For each model in best_params.yaml:
      - Classical models: runs LOOG with scaler+clf, averages fold metrics, saves final Pipeline(.joblib), dumps SGD coefficients.
      - Deep models (LSTM/VAE): runs a single train/val split on sliding windows, records train_elbo, val_elbo, gap; saves final state_dict (.pth).
    """
    os.makedirs(models_dir, exist_ok=True)
    params_dict = load_model_params(model_names)  # load best_params.yaml
    all_results = []

    # Identify deep‐learning model names by prefix
    dl_prefixes = ("lstm", "vae")
    dl_models = {
        name for name in params_dict.keys()
        if name.lower().startswith(dl_prefixes)
    }

    for model_name, params in tqdm(params_dict.items(), desc="Models"):
        if model_name in dl_models:
            # --------------------------
            # Deep‐learning training
            # --------------------------
            @log_performance(model_name)
            def _run_dl():
                # 1) Build sliding windows from df
                windows = generate_windows(
                    df,
                    feature_cols,
                    seq_len=params["seq_len"],
                    stride=1
                )
                # 2) Train/val split
                train_w, val_w = train_val_split(windows, val_frac=0.2)

                # 3) DataLoaders
                train_loader = DataLoader(
                    SequenceDataset(train_w),
                    batch_size=params["batch_size"],
                    shuffle=True,
                    num_workers=0
                )
                val_loader = DataLoader(
                    SequenceDataset(val_w),
                    batch_size=params["batch_size"],
                    shuffle=False,
                    num_workers=0
                )

                # 4) Model & optimizer
                device = torch.device("cpu")
                model = MODEL_REGISTRY[model_name](
                    input_dim=len(feature_cols),
                    hidden_dim=params["hidden_dim"],
                    latent_dim=params["latent_dim"],
                    num_layers=params["num_layers"],
                ).to(device)
                optimizer = torch.optim.Adam(model.parameters(), lr=params["lr"])
                patience = 5
                best_val = float("inf")
                # 5) Train loop with no early stopping (record final epoch metrics)
                for epoch in range(1, params.get("max_epochs", 50) + 1):
                    train_loss = train_epoch(model, train_loader, optimizer, device)
                    val_loss   = eval_loss(model, val_loader, device)
                    gap = val_loss - train_loss
                    print(f"Epoch {epoch:02d} → Train ELBO: {train_loss:.4f} | "
                        f"Val ELBO: {val_loss:.4f} | Gap: {gap:.4f}")

                    # d) Early stopping on val ELBO
                    if val_loss < best_val - 1e-4:
                        best_val = val_loss
                        epochs_no_improve = 0
                    else:
                        epochs_no_improve += 1

                    if epochs_no_improve >= patience:
                        print(f"⏹️  Early stopping after {epoch} epochs (no improvement in {patience}).")
                        break

                # Return the last epoch’s metrics
                return {"train_elbo": train_loss, "val_elbo": val_loss}

            dl_metrics, perf = _run_dl()
            train_elbo = dl_metrics["train_elbo"]
            val_elbo   = dl_metrics["val_elbo"]
            gap        = val_elbo - train_elbo

            # Save weights
            save_path = os.path.join(models_dir, f"{model_name}.pth")
            torch.save(
                MODEL_REGISTRY[model_name](
                    input_dim=len(feature_cols),
                    hidden_dim=params["hidden_dim"],
                    latent_dim=params["latent_dim"],
                    num_layers=params["num_layers"],
                ).state_dict(),
                save_path
            )

            # Summary for this model
            summary = {
                "Experiment": experiment_name,
                "Validation": "train_val_split",
                "Model": model_name,
                "train_elbo": round(train_elbo, 4),
                "val_elbo":   round(val_elbo, 4),
                "gap":        round(gap, 4),
                **perf,
                "model_path": save_path,
            }
            all_results.append(summary)

        else:
            # --------------------------
            # Classical LOOG training
            # --------------------------
            @log_performance(model_name)
            def _run_loog():
                res_list = []
                logo = LeaveOneGroupOut()
                for test_inst in df["pod"].unique():
                    train_df = df[df["pod"] != test_inst]
                    test_df  = df[df["pod"] == test_inst]

                    X_train = train_df[feature_cols].values
                    y_train = train_df[label_cols].values.ravel()
                    X_test  = test_df[feature_cols].values
                    y_test  = test_df[label_cols].values.ravel()

                    pipe = Pipeline([
                        ("scaler", StandardScaler()),
                        ("clf", MODEL_REGISTRY[model_name](**params)),
                    ])

                    res = train_and_evaluate(
                        model_name,
                        pipe,
                        X_train,
                        y_train,
                        X_test,
                        y_test,
                        experiment_name,
                        test_inst,
                    )
                    res_list.append(res)

                return res_list

            model_results, perf = _run_loog()

            # Average fold metrics
            df_res = pd.DataFrame(model_results).drop(columns=["Model", "Test_Instance"])
            avg_metrics = df_res.mean(numeric_only=True).to_dict()

            # Fit final Pipeline on full data
            final_pipe = Pipeline([
                ("scaler", StandardScaler()),
                ("clf", MODEL_REGISTRY[model_name](**params)),
            ])
            final_pipe.fit(df[feature_cols].values, df[label_cols].values.ravel())

            out_path = os.path.join(models_dir, f"{model_name}.joblib")
            dump(final_pipe, out_path)

            # If SGDClassifier, export coefficients
            if model_name == "SGDClassifier":
                coef_clf = final_pipe.named_steps["clf"]
                coefs = coef_clf.coef_.ravel()
                coef_dict = dict(zip(feature_cols, coefs.tolist()))
                yaml_path = os.path.join(models_dir, f"{model_name}_coefficients.yaml")
                with open(yaml_path, "w") as yf:
                    yaml.safe_dump({"coefficients": coef_dict}, yf)

            # Build summary row
            summary = {
                "Experiment": experiment_name,
                "Validation":  "LeaveOneGroupOut",
                "Model":       model_name,
                **{k: round(v, 4) for k, v in avg_metrics.items()},
                **perf,
                "model_path": out_path,
            }
            all_results.append(summary)

    return pd.DataFrame(all_results)


def fast_optuna_search(
    df: pd.DataFrame,
    features: List[str],
    seq_lens: List[int],
    device: torch.device,
    n_trials: int = 10,
    max_epochs: int = 8,
    val_frac: float = 0.2,
    stride: int = 1,
    seed: int = 42,
) -> Tuple[Dict[str, Any], float, float]:
    """
    Returns: (best_params, best_val_elbo, best_train_elbo)
    """
    # 1) prepare windows
    all_windows_np = {
        L: generate_windows(df, features, seq_len=L, stride=stride)
        for L in seq_lens
    }
    rng = np.random.RandomState(seed)
    for L, W in all_windows_np.items():
        idx = rng.choice(len(W), size=min(2000, len(W)), replace=False)
        all_windows_np[L] = W[idx]
    all_windows_t = {
        L: torch.from_numpy(W.astype(np.float32))
        for L, W in all_windows_np.items()
    }

    def objective(trial):
        # sample hparams
        seq_len    = trial.suggest_categorical("seq_len", seq_lens)
        hidden_dim = trial.suggest_categorical("hidden_dim", [64, 128])
        latent_dim = trial.suggest_categorical("latent_dim", [16, 32])
        num_layers = trial.suggest_int("num_layers", 1, 2)
        lr         = trial.suggest_float("lr", 1e-4, 1e-2, log=True)
        batch_size = trial.suggest_categorical("batch_size", [64, 128])

        # split data
        W_t = all_windows_t[seq_len]
        n = W_t.size(0)
        cut = int(n * (1 - val_frac))
        train_t, val_t = W_t[:cut], W_t[cut:]

        train_loader = torch.utils.data.DataLoader(
            torch.utils.data.TensorDataset(train_t, train_t),
            batch_size=batch_size, shuffle=True, num_workers=0
        )
        val_loader = torch.utils.data.DataLoader(
            torch.utils.data.TensorDataset(val_t, val_t),
            batch_size=batch_size, shuffle=False, num_workers=0
        )

        # init model & optimizer
        model = LSTMVAE(len(features), hidden_dim, latent_dim, num_layers).to(device)
        optimizer = torch.optim.Adam(model.parameters(), lr=lr)

        best_train = float("inf")
        best_val   = float("inf")

        for epoch in range(1, max_epochs + 1):
            # train and get training ELBO
            train_loss = train_epoch(model, train_loader, optimizer, device)
            best_train = min(best_train, train_loss)

            # eval
            val_loss = eval_loss(model, val_loader, device)
            best_val  = min(best_val, val_loss)

            # report & prune
            trial.report(val_loss, epoch)
            if trial.should_prune():
                raise optuna.TrialPruned()

        # store train ELBO so we can retrieve it later
        trial.set_user_attr("train_elbo", best_train)
        return best_val  # Optuna minimizes this

    study = optuna.create_study(
        direction="minimize",
        pruner=optuna.pruners.SuccessiveHalvingPruner(
            min_resource=1, reduction_factor=2, min_early_stopping_rate=0
        ),
        sampler=optuna.samplers.TPESampler(seed=seed),
    )
    study.optimize(objective, n_trials=n_trials)

    best = study.best_trial
    best_params = best.params
    best_val    = best.value
    best_train  = best.user_attrs["train_elbo"]
    return best_params, best_val, best_train



def run_hyperparameter_tuning(
    X: np.ndarray,
    groups: np.ndarray,
    features: List[str],
    y: np.ndarray | None = None,
    model_names: List[str] | None = None,
    cv_splits: int = 5,
    scoring: Dict[str, str] | None = None,
    refit_metric: str = "avg_precision",
    n_jobs: int = -1,
    registry: Dict[str, Any] = MODEL_REGISTRY,
    models_dir: str = "models",
    params_file: str = "best_params.yaml",
    device: torch.device | str = "cpu",
    # DL‑specific kwargs
    seq_lens: List[int] = [50, 100],
    dl_n_trials: int = 8,
    dl_max_epochs: int = 8,
    dl_val_frac: float = 0.2,
    dl_stride: int = 1,
    dl_seed: int = 42,
) -> pd.DataFrame:
    """
    For SKLearn models: runs GridSearchCV.
    For DL models (filter by name): runs fast_optuna_search.
    Saves best_params under each model key in params_file,
    serializes models via state_dict (.pth) into models_dir,
    and returns a summary DataFrame.
    """
    scoring = scoring or {"roc_auc": "roc_auc", "avg_precision": "average_precision"}
    params_path = Path(params_file)
    # load existing params.yaml
    if params_path.exists():
        existing = yaml.safe_load(params_path.read_text()) or {}
        if not isinstance(existing, dict):
            raise ValueError(f"{params_file} must contain a dict at top-level")
    else:
        existing = {}

    os.makedirs(models_dir, exist_ok=True)

    results = []
    cv = StratifiedGroupKFold(n_splits=cv_splits)

    # determine which names to tune with DL vs SKLearn
    dl_models = {name for name in (model_names or registry.keys()) if name.lower().startswith(("lstm","vae"))}

    for name in (model_names or registry.keys()):
        if name in dl_models:
            # Deep‑learning path
            print(f"\n▶ Tuning DL model {name} with Optuna…")
            best_params, val_elbo, train_elbo = fast_optuna_search(
                df = X,                  # here X must be DataFrame for windows
                features = features,
                seq_lens = seq_lens,
                device = torch.device(device),
                n_trials = dl_n_trials,
                max_epochs = dl_max_epochs,
                val_frac  = dl_val_frac,
                stride    = dl_stride,
                seed      = dl_seed,
            )

            # Save weights
            model_cls = registry[name]
            # instantiate the final model with best hparams
            allowed = {"hidden_dim", "latent_dim", "num_layers"}
            dl_kwargs = {k: v for k, v in best_params.items() if k in allowed}
            model = model_cls(input_dim=len(features), **dl_kwargs).to(device)
        
            # save the trained weights
            save_path = os.path.join(models_dir, f"{name}.pth")
            torch.save(model.state_dict(), save_path)

            # Update YAML
            existing[name] = best_params
            # write back
            with open(params_file, "w") as f:
                yaml.safe_dump(existing, f, sort_keys=False)

            # collect metrics
            gap = train_elbo - val_elbo
            results.append({
                "model": name,
                "best_params": best_params,
                "train_elbo": train_elbo,
                "val_elbo": val_elbo,
                "gap": gap,
                "model_path": save_path
            })

        else:
            # SKLearn path
            print(f"\n▶ Running GridSearchCV for {name}…")
            pipe = Pipeline([("scaler", StandardScaler()), ("clf", registry[name]())])
            grid = GridSearchCV(
                pipe,
                param_grid = load_and_filter_grids([name], registry)[name],
                cv = cv,
                scoring = scoring,
                refit = refit_metric,
                n_jobs = n_jobs,
            )
            grid.fit(X, y, groups=groups)
            bp = grid.best_params_
            # strip 'clf__'
            clean = {k.replace("clf__", ""): v for k, v in bp.items()}

            # Save SKLearn model
            sk_path = os.path.join(models_dir, f"{name}.joblib")
            dump(grid.best_estimator_, sk_path)

            # Update YAML
            existing[name] = clean
            with open(params_file, "w") as f:
                yaml.safe_dump(existing, f, sort_keys=False)

            # collect metrics
            metrics = {
                m: grid.cv_results_[f"mean_test_{m}"][grid.best_index_]
                for m in scoring
            }
            results.append({
                "model": name,
                "best_params": clean,
                **metrics,
                "model_path": sk_path
            })

    # return as DataFrame
    df = pd.DataFrame(results)
    return df



def run_grid_search(
    X,
    y,
    groups,
    model_names: list[str] | None = None,
    cv_splits: int = 5,
    scoring: dict | None = None,
    refit_metric: str = "avg_precision",
    n_jobs: int = -1,
    registry: dict[str, type] = MODEL_REGISTRY,
    models_dir: str = MODELS_DIR,
    model_params_dir: str = BEST_FILE,
):
    """
    1) loads & filters all grids via load_and_filter_grids()
    2) for each model_name:
         • builds a Pipeline(scaler, clf)
         • runs GridSearchCV over its sub-grid
         • saves best_params to BEST_FILE under that model_name
         • saves the trained best_estimator to output_dir or DEFAULT_MODELS_DIR
         • collects (model_name, best_estimator, best_params, model_path)
    """
    scoring = scoring or {"roc_auc": "roc_auc", "avg_precision": "average_precision"}

    # resolve models output directory

    # load & filter grids
    grids = load_and_filter_grids(model_names, registry)

    cv = StratifiedGroupKFold(n_splits=cv_splits)
    all_results = []

    for name, param_grid in tqdm(grids.items(), desc="Grid-Searching Models", unit="model"):
        print(f"\n▶ Running grid for {name} ({len(param_grid)} configs)…")
        pipe = Pipeline([("scaler", StandardScaler()), ("clf", registry[name]())])
        grid = GridSearchCV(
            pipe,
            param_grid=param_grid,
            cv=cv,
            scoring=scoring,
            refit=refit_metric,
            n_jobs=n_jobs,
        )
        total_fits = cv.get_n_splits(X, y, groups) * sum(len(g) for g in param_grid)
        with tqdm_joblib(tqdm(total=total_fits, desc=f"GridSearch-{name}", unit="fit")):
            grid.fit(X, y, groups=groups)

        best_params = grid.best_params_
        best_estimator = grid.best_estimator_
        print(f"✔ {name} best_params: {best_params}")

        best_score = grid.best_score_
        model_params_path = Path(model_params_dir) / "best_params.yaml"
        metrics = {m: grid.cv_results_[f"mean_test_{m}"][grid.best_index_] for m in scoring}

        if model_params_path.exists():
            with open(model_params_path, "r") as f:
                existing = yaml.safe_load(f) or {}
            if not isinstance(existing, dict):
                raise ValueError(f"Invalid format in {model_params_path}")
            bests = existing
        else:
            bests = {}
        # update only this model's parameters
        clean_params = {
            (key[len("clf__") :] if key.startswith("clf__") else key): val
            for key, val in best_params.items()
        }
        bests[name] = clean_params
        # write back, preserving ordering
        with open(model_params_path, "w") as f:
            yaml.safe_dump(bests, f, sort_keys=False)

        # save the trained model
        model_path = os.path.join(models_dir, f"{name}.joblib")
        dump(best_estimator, model_path)
        print(f"→ saved trained model to {model_path}")
        
        all_results.append(
            {
                "model": name,
                "best_params": best_params,
                "best_score": best_score,
                **metrics,
                "model_path": model_path,
            }
        )
    # build and save summary DataFrame
    df_summary = pd.DataFrame(all_results)

    return df_summary


def run_model(
    pod_id: str,
    timestamp: str,
    pod_state: str,
    features: Dict[str, float],
    model_name: str = "SGDClassifier",
    models_dir: str = MODELS_DIR,
) -> Dict[str, Any]:
    """
    Load your saved Pipeline(scaler,clf), pull out the steps, 
    transform the raw features, then compute w·x + b and per-feature contributions.
    """
    # 1) Load the saved pipeline
    model_path = os.path.join(models_dir, f"{model_name}.joblib")
    pipe = load(model_path)
    if not isinstance(pipe, Pipeline):
        raise RuntimeError(f"Expected a Pipeline object, got {type(pipe)}")

    # 2) Extract steps
    scaler    = pipe.named_steps.get("scaler")
    classifier = pipe.named_steps.get("clf")
    if scaler is None or classifier is None:
        raise RuntimeError("Pipeline must contain 'scaler' and 'clf' steps")

    # 3) Preserve the same feature order your engineer_feature produced
    feature_names = list(features.keys())
    x_raw = np.array([features[name] for name in feature_names], dtype=float)

    # 4) Scale your features exactly as in training
    x_scaled = scaler.transform(x_raw.reshape(1, -1)).ravel()

    # 5) Pull coefficients & intercept from the classifier
    coefs     = classifier.coef_.ravel()
    intercept = float(classifier.intercept_[0]) if hasattr(classifier, "intercept_") else 0.0

    # 6) Compute per‑feature contributions
    contributions = {
        feature_names[i]: float(coefs[i] * x_scaled[i])
        for i in range(len(feature_names))
    }
    # include bias as its own slice
    contributions["bias"] = intercept

    # 7) Decision score & anomaly flag
    score      = float(np.dot(coefs, x_scaled) + intercept)
    is_anomaly = 1 if score > 0 else 0

    # 8) Return the enriched payload
    return {
        "pod_id":           pod_id,
        "timestamp":        timestamp,
        "pod_state":        pod_state,
        "is_anomaly":       is_anomaly,
        "score":            score,
        "contributions":    contributions,
    }

app = typer.Typer()


@app.command()
def main(
    # ---- REPLACE DEFAULT PATHS AS APPROPRIATE ----
    labeled_dataset_path: Path = PROCESSED_DATA_DIR,
    features_path: Path = FEATURES_LIST,
    model_dir: Path = MODELS_DIR,
    grid_search: bool = typer.Option(
        False, "--grid-search", help="Run hyperparameter grid search"
    ),
    train: bool = typer.Option(False, "--train", help="Run model training"),
    models: List[str] = typer.Option(
        None, "--models", help="Specific model names to run (default all)"
    ),
    # -----------------------------------------
):

    # Load feature dataset
    features_path = os.path.join(features_path, "feature_list.json")
    # Load dataset and features
    df = load_dataset_by_type("csv", labeled_dataset_path)
    feature_cols = load_list_from_json(features_path)

    # Run grid search if requested
    if grid_search:
        logger.info("Starting grid search for models: %s", models or "all")
        results_df = run_grid_search(
            df[feature_cols].values,
            df[LABEL_COL_LIST].values.ravel(),
            df["pod"].values,
            model_names=models,
        )
        logger.success("Grid search completed.")
        summary_csv = os.path.join(model_dir, "grid_search_results.csv")
        results_df.to_csv(summary_csv, index=False)
    # Run model training if requested
    if train:
        logger.info("Starting model training for models: %s", models or "all")
        results_df = run_model_training(
            df,
            feature_cols,
            LABEL_COL_LIST,
            experiment_name="DefaultExperiment",
            model_names=models,
        )
        # Save results to CSV
        out_csv = os.path.join(model_dir, "training_results.csv")
        results_df.to_csv(out_csv, index=False)
        logger.success("Model training completed. Results saved to %s", out_csv)

    # Warn if no action
    if not grid_search and not train:
        logger.warning("No action selected. Use --grid-search and/or --train flags.")


if __name__ == "__main__":
    app()
