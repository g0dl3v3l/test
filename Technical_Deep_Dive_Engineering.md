# Anomaly Detection System - Technical Deep Dive for Engineering Teams

## 🏗️ **System Architecture Overview**

### **High-Level Architecture**
```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Data Sources  │    │  Processing     │    │   AI Engine     │
│                 │    │   Pipeline      │    │                 │
│ • Kubernetes    │───▶│                 │───▶│ • LSTM-VAE      │
│ • Prometheus    │    │ • S3 Storage    │    │ • Feature Eng.  │
│ • Thanos        │    │ • Data Prep     │    │ • Anomaly Det.  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   API Layer     │    │   Frontend      │    │   Monitoring    │
│                 │    │                 │    │                 │
│ • FastAPI       │◀───│ • React/Vite    │    │ • Real-time     │
│ • REST APIs     │    │ • Material-UI   │    │ • Alerts        │
│ • WebSocket     │    │ • Recharts      │    │ • Dashboards    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

---

## 🔧 **Core Components Deep Dive**

### **1. Data Pipeline Architecture**

#### **S3 Data Ingestion**
```python
# Key Components:
# - s3fs: High-performance S3 filesystem interface
# - PyArrow: Columnar data processing
# - Pandas: Data manipulation and analysis

class S3DataPipeline:
    def __init__(self, bucket: str, prefix: str):
        self.fs = s3fs.S3FileSystem()
        self.bucket = bucket
        self.prefix = prefix
    
    def read_parquet_time_range(self, hours: int) -> pd.DataFrame:
        """Efficiently read parquet files within time range"""
        now = datetime.now(timezone.utc)
        start = now - timedelta(hours=hours)
        
        # List objects with time filtering
        keys = self._list_objects_with_timestamps(start, now)
        
        # Parallel reading with PyArrow
        dataset = ds.dataset([f"s3://{self.bucket}/{key}" for key in keys])
        return dataset.to_table().to_pandas()
```

**Key Technical Features:**
- **Parallel Processing**: Multiple parquet files read concurrently
- **Memory Efficient**: Streaming reads for large datasets
- **Time-based Filtering**: Only loads relevant time windows
- **Format Agnostic**: Supports both parquet and CSV formats

#### **Data Transformation Pipeline**
```python
# Long-to-Wide Format Conversion
def pivot_long_to_wide(df: pd.DataFrame) -> pd.DataFrame:
    """Convert metrics from long format to wide format"""
    return df.pivot_table(
        index=['timestamp', 'pod', 'namespace'],
        columns='metric_key',
        values='value',
        aggfunc='first'
    ).reset_index()
```

**Data Flow:**
1. **Raw Data**: Long format (metric_key, value, timestamp, pod, namespace)
2. **Pivot**: Wide format (one column per metric)
3. **Feature Engineering**: Rolling statistics, percentage changes
4. **Normalization**: Z-score normalization per pod baseline

---

### **2. LSTM-VAE Model Architecture**

#### **Model Components**
```python
class LSTMEncoder(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int, latent_dim: int, num_layers: int):
        super().__init__()
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True)
        self.fc_mu = nn.Linear(hidden_dim, latent_dim)
        self.fc_logvar = nn.Linear(hidden_dim, latent_dim)
    
    def forward(self, x):
        # x: [batch_size, seq_len, input_dim]
        lstm_out, _ = self.lstm(x)
        # Use last timestep output
        last_output = lstm_out[:, -1, :]
        
        mu = self.fc_mu(last_output)
        logvar = self.fc_logvar(last_output)
        return mu, logvar

class LSTMDecoder(nn.Module):
    def __init__(self, latent_dim: int, hidden_dim: int, output_dim: int, num_layers: int):
        super().__init__()
        self.fc_z = nn.Linear(latent_dim, hidden_dim)
        self.lstm = nn.LSTM(hidden_dim, hidden_dim, num_layers, batch_first=True)
        self.fc_out = nn.Linear(hidden_dim, output_dim)
    
    def forward(self, z, seq_len):
        # z: [batch_size, latent_dim]
        h0 = self.fc_z(z).unsqueeze(0).repeat(self.num_layers, 1, 1)
        c0 = torch.zeros_like(h0)
        
        # Generate sequence
        dec_in = torch.zeros(z.size(0), seq_len, h0.size(-1))
        out, _ = self.lstm(dec_in, (h0, c0))
        return self.fc_out(out)
```

#### **Model Hyperparameters**
```yaml
LSTMVAE:
  seq_len: 100          # Sequence length (time steps)
  hidden_dim: 64        # LSTM hidden dimension
  latent_dim: 16        # Latent space dimension
  num_layers: 1         # Number of LSTM layers
  lr: 0.005399484409787433  # Learning rate
  batch_size: 128       # Training batch size
```

**Technical Specifications:**
- **Input Dimensions**: Variable (depends on available metrics)
- **Sequence Length**: 100 timesteps (configurable)
- **Latent Space**: 16-dimensional bottleneck
- **Training**: Unsupervised learning on normal data only
- **Inference**: Real-time scoring with reconstruction error

---

### **3. Feature Engineering Pipeline**

#### **Rolling Statistics**
```python
def create_rolling_features(df: pd.DataFrame, base_cols: List[str]) -> pd.DataFrame:
    """Create rolling mean and standard deviation features"""
    roll_window = '5min'  # 5-minute rolling window
    
    for col in base_cols:
        # Rolling mean
        df[f'{col}_roll_mean'] = (
            df[col]
            .rolling(roll_window)
            .mean()
            .ffill()
            .fillna(0)
        )
        
        # Rolling standard deviation
        df[f'{col}_roll_std'] = (
            df[col]
            .rolling(roll_window)
            .std()
            .ffill()
            .fillna(0)
        )
        
        # Percentage change
        df[f'{col}_pct_change'] = df[col].pct_change().fillna(0)
    
    return df
```

#### **Normalization Strategy**
```python
def per_pod_zscore_normalization(df: pd.DataFrame, features: List[str]) -> pd.DataFrame:
    """Z-score normalization per pod baseline"""
    df_norm = df.copy()
    
    for feat in features:
        # Group by pod and normalize
        grouped = df_norm.groupby('pod')[feat]
        df_norm[feat] = (grouped.transform(lambda x: x - x.mean()) / 
                        grouped.transform(lambda x: x.std().clip(lower=1e-3)))
    
    return df_norm
```

**Feature Engineering Pipeline:**
1. **Base Metrics**: CPU, Memory, Network I/O
2. **Rolling Features**: 5-minute rolling statistics
3. **Derived Features**: Percentage changes, ratios
4. **Normalization**: Per-pod Z-score normalization
5. **Feature Selection**: Dynamic based on available metrics

---

### **4. Real-time Processing Architecture**

#### **Window Generation**
```python
def generate_windows_with_meta(
    df: pd.DataFrame,
    features: List[str],
    seq_len: int,
    stride: int = 1
) -> Tuple[np.ndarray, List[Dict]]:
    """Generate sliding windows with metadata"""
    windows = []
    metas = []
    
    for i in range(0, len(df) - seq_len + 1, stride):
        window_data = df.iloc[i:i + seq_len][features].values
        metadata = {
            'pod': df.iloc[i + seq_len - 1]['pod'],
            'namespace': df.iloc[i + seq_len - 1]['namespace'],
            'start_time': df.iloc[i]['timestamp'],
            'end_time': df.iloc[i + seq_len - 1]['timestamp']
        }
        
        windows.append(window_data)
        metas.append(metadata)
    
    return np.stack(windows), metas
```

#### **Anomaly Detection Logic**
```python
def detect_anomalies(windows: np.ndarray, model: LSTMVAE, threshold: float) -> List[bool]:
    """Detect anomalies using reconstruction error"""
    model.eval()
    with torch.no_grad():
        # Get reconstructions
        x_rec, mu, logvar = model(torch.FloatTensor(windows))
        
        # Calculate reconstruction error
        mse = F.mse_loss(x_rec, torch.FloatTensor(windows), reduction='none')
        reconstruction_error = mse.mean(dim=(1, 2))  # Average over sequence and features
        
        # Apply threshold
        anomalies = reconstruction_error > threshold
        return anomalies.tolist()
```

---

### **5. API Architecture**

#### **FastAPI Backend Structure**
```
AnomalyzerAPI/
├── app/
│   ├── main.py                 # FastAPI application entry point
│   ├── config.py              # Configuration management
│   ├── routers/
│   │   ├── data.py            # Data management endpoints
│   │   ├── pods.py            # Pod status endpoints
│   │   ├── simulation.py      # Simulation control endpoints
│   │   └── metrics.py         # Metrics and episodes endpoints
│   ├── services/
│   │   ├── data_service.py    # Data processing service
│   │   ├── simulation_service.py  # Simulation controller
│   │   ├── metrics_service.py # Metrics aggregation
│   │   └── model_service.py   # Model metadata service
│   ├── utils/
│   │   └── s3_io.py          # S3 data access utilities
│   └── schemas/
│       └── data_schemas.py    # Pydantic data models
```

#### **Key API Endpoints**
```python
# Core API Endpoints
@app.post("/simulation/start")
async def start_simulation(request: SimulationRequest):
    """Start anomaly detection simulation"""
    
@app.get("/pods/all")
async def get_all_pods():
    """Get all monitored pods with status"""
    
@app.get("/pods/{pod_id}/dl_summary")
async def get_pod_dl_summary(pod_id: str):
    """Get deep learning anomaly summary for pod"""
    
@app.get("/pods/{pod_id}/episodes")
async def get_pod_episodes(pod_id: str, start_ts: Optional[str] = None):
    """Get anomaly episodes for specific pod"""
    
@app.get("/model/info")
async def get_model_info():
    """Get model metadata and configuration"""
```

---

### **6. Frontend Architecture**

#### **React/Vite Frontend Structure**
```
frontend/
├── src/
│   ├── components/
│   │   ├── PodList.jsx        # Main pod listing component
│   │   ├── PodDetail.jsx      # Individual pod details
│   │   ├── EpisodeView.jsx    # Anomaly episode visualization
│   │   └── SimulationControl.jsx  # Simulation controls
│   ├── services/
│   │   └── api.js            # API client with Axios
│   ├── hooks/
│   │   └── useSimulation.js  # Custom React hooks
│   └── utils/
│       └── formatters.js     # Data formatting utilities
```

#### **State Management**
```javascript
// Custom hook for simulation state
const useSimulation = () => {
  const [status, setStatus] = useState('idle');
  const [pods, setPods] = useState([]);
  const [episodes, setEpisodes] = useState({});
  
  const startSimulation = async (hours = 3) => {
    setStatus('starting');
    await api.startSimulation({ hours });
    setStatus('running');
  };
  
  return { status, pods, episodes, startSimulation };
};
```

---

### **7. Performance Optimizations**

#### **Data Processing Optimizations**
```python
# Parallel S3 reads
def read_parquet_parallel(keys: List[str]) -> pd.DataFrame:
    """Read multiple parquet files in parallel"""
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(read_single_parquet, key) for key in keys]
        dfs = [future.result() for future in futures]
    return pd.concat(dfs, ignore_index=True)

# Memory-efficient window generation
def generate_windows_chunked(df: pd.DataFrame, chunk_size: int = 1000):
    """Generate windows in chunks to manage memory"""
    for i in range(0, len(df), chunk_size):
        chunk = df.iloc[i:i + chunk_size]
        yield generate_windows_for_chunk(chunk)
```

#### **Model Inference Optimizations**
```python
# Batch processing for inference
def batch_inference(windows: np.ndarray, model: LSTMVAE, batch_size: int = 32):
    """Process windows in batches for memory efficiency"""
    results = []
    for i in range(0, len(windows), batch_size):
        batch = windows[i:i + batch_size]
        batch_results = model(torch.FloatTensor(batch))
        results.extend(batch_results)
    return results
```

---

### **8. Monitoring and Observability**

#### **Logging Strategy**
```python
import logging
from loguru import logger

# Structured logging configuration
logger.add(
    "logs/anomaly_detection.log",
    rotation="1 day",
    retention="30 days",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
    level="INFO"
)

# Key logging points
logger.info(f"Processing {len(windows)} windows with threshold={threshold}")
logger.warning(f"Anomaly detected in pod {pod_id} at {timestamp}")
logger.error(f"Model inference failed: {error}")
```

#### **Metrics Collection**
```python
# Performance metrics
@log_performance("anomaly_detection")
def run_dl_batch(self, df: pd.DataFrame, feature_cols: List[str]):
    """Decorated function for performance monitoring"""
    start_time = time.time()
    # ... processing logic ...
    duration = time.time() - start_time
    logger.info(f"Processed {len(df)} rows in {duration:.2f}s")
```

---

### **9. Configuration Management**

#### **Environment Configuration**
```python
# app/config.py
import os
from typing import Optional

class Config:
    # S3 Configuration
    S3_BUCKET: str = os.getenv("S3_BUCKET", "breeze-thanos-metrics")
    S3_PREFIX: str = os.getenv("S3_PREFIX", "metrics/")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
    
    # Data Processing
    REALTIME_HOURS: int = int(os.getenv("REALTIME_HOURS", "3"))
    SEQUENCE_LENGTH: int = int(os.getenv("SEQUENCE_LENGTH", "100"))
    
    # Model Configuration
    ANOMALY_THRESHOLD: float = float(os.getenv("ANOMALY_THRESHOLD", "0.90"))
    BATCH_SIZE: int = int(os.getenv("BATCH_SIZE", "128"))
    
    # API Configuration
    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    CORS_ORIGINS: List[str] = os.getenv("CORS_ORIGINS", "http://localhost:3001").split(",")
```

#### **Model Configuration**
```yaml
# kcad/configs/best_params.yaml
LSTMVAE:
  seq_len: 100
  hidden_dim: 64
  latent_dim: 16
  num_layers: 1
  lr: 0.005399484409787433
  batch_size: 128

# kcad/configs/baseline.yaml
threshold: 0.90
means:
  pod_cpu_usage_cores: 0.5
  pod_memory_usage_bytes: 1073741824
  # ... other baseline statistics
```

---

### **10. Deployment Architecture**

#### **Docker Configuration**
```dockerfile
# Multi-stage build for production
FROM python:3.11-slim as base

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY . /app
WORKDIR /app

# Production configuration
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### **Kubernetes Deployment**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: anomaly-detector
spec:
  replicas: 3
  selector:
    matchLabels:
      app: anomaly-detector
  template:
    metadata:
      labels:
        app: anomaly-detector
    spec:
      containers:
      - name: anomaly-detector
        image: anomaly-detector:latest
        ports:
        - containerPort: 8000
        env:
        - name: S3_BUCKET
          value: "breeze-thanos-metrics"
        - name: AWS_REGION
          value: "us-east-1"
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
```

---

### **11. Testing Strategy**

#### **Unit Testing**
```python
import pytest
import pandas as pd
import numpy as np

class TestAnomalyDetection:
    def test_window_generation(self):
        """Test sliding window generation"""
        df = create_test_dataframe()
        windows, metas = generate_windows_with_meta(df, ['cpu', 'memory'], seq_len=10)
        
        assert len(windows) > 0
        assert windows.shape[1] == 10  # sequence length
        assert windows.shape[2] == 2   # number of features
        
    def test_anomaly_detection(self):
        """Test anomaly detection logic"""
        model = load_test_model()
        normal_data = create_normal_test_data()
        anomalous_data = create_anomalous_test_data()
        
        normal_scores = model.score(normal_data)
        anomalous_scores = model.score(anomalous_data)
        
        assert np.mean(anomalous_scores) > np.mean(normal_scores)
        
    def test_s3_data_loading(self):
        """Test S3 data loading functionality"""
        s3_pipeline = S3DataPipeline("test-bucket", "test-prefix")
        # Mock S3 responses for testing
        with patch('s3fs.S3FileSystem') as mock_s3:
            mock_s3.return_value.ls.return_value = ["test-file.parquet"]
            df = s3_pipeline.read_parquet_time_range(hours=1)
            assert isinstance(df, pd.DataFrame)
```

#### **Integration Testing**
```python
class TestAPIIntegration:
    def test_simulation_workflow(self):
        """Test complete simulation workflow"""
        # Start simulation
        response = client.post("/simulation/start", json={"hours": 1})
        assert response.status_code == 200
        
        # Check simulation status
        response = client.get("/simulation/status")
        assert response.json()["status"] == "running"
        
        # Get pods
        response = client.get("/pods/all")
        assert len(response.json()) > 0
        
        # Get pod details
        pod_id = response.json()[0]["pod_id"]
        response = client.get(f"/pods/{pod_id}/dl_summary")
        assert response.status_code == 200
```

---

### **12. Security Considerations**

#### **Data Security**
```python
# S3 Access Control
class SecureS3Access:
    def __init__(self):
        self.session = boto3.Session(
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_REGION")
        )
        self.s3 = self.session.client('s3')
    
    def read_with_encryption(self, bucket: str, key: str):
        """Read S3 object with server-side encryption"""
        return self.s3.get_object(
            Bucket=bucket,
            Key=key,
            SSECustomerAlgorithm='AES256'
        )
```

#### **API Security**
```python
# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Rate Limiting
from slowapi import Limiter
limiter = Limiter(key_func=get_remote_address)

@app.post("/simulation/start")
@limiter.limit("10/minute")
async def start_simulation(request: Request, simulation_request: SimulationRequest):
    """Rate-limited simulation endpoint"""
```

---

### **13. Performance Benchmarks**

#### **System Performance Metrics**
```python
# Performance monitoring
class PerformanceMonitor:
    def __init__(self):
        self.metrics = {
            'data_loading_time': [],
            'feature_engineering_time': [],
            'model_inference_time': [],
            'total_processing_time': []
        }
    
    def record_metric(self, metric_name: str, duration: float):
        """Record performance metric"""
        self.metrics[metric_name].append(duration)
        
    def get_performance_summary(self):
        """Get performance summary statistics"""
        summary = {}
        for metric, values in self.metrics.items():
            if values:
                summary[metric] = {
                    'mean': np.mean(values),
                    'median': np.median(values),
                    'p95': np.percentile(values, 95),
                    'p99': np.percentile(values, 99)
                }
        return summary
```

#### **Expected Performance**
- **Data Loading**: 2-5 seconds for 3 hours of data
- **Feature Engineering**: 1-3 seconds for 1000+ pods
- **Model Inference**: 0.5-2 seconds for 1000 windows
- **Total Processing**: 5-10 seconds end-to-end
- **Memory Usage**: 512MB - 1GB typical
- **CPU Usage**: 250m - 500m cores

---

### **14. Troubleshooting Guide**

#### **Common Issues and Solutions**

**Issue**: Model not detecting anomalies
```python
# Debug: Check threshold configuration
def debug_anomaly_detection(model, data, threshold):
    scores = model.score(data)
    print(f"Score distribution: min={scores.min():.4f}, max={scores.max():.4f}")
    print(f"Threshold: {threshold}")
    print(f"Anomalies detected: {(scores > threshold).sum()}")
    
    # Adjust threshold if needed
    if (scores > threshold).sum() == 0:
        new_threshold = np.percentile(scores, 95)
        print(f"Suggested threshold: {new_threshold:.4f}")
```

**Issue**: S3 data loading failures
```python
# Debug: Check S3 connectivity and permissions
def debug_s3_access(bucket: str, prefix: str):
    try:
        fs = s3fs.S3FileSystem()
        files = fs.ls(f"{bucket}/{prefix}")
        print(f"Found {len(files)} files in S3")
        return True
    except Exception as e:
        print(f"S3 access error: {e}")
        return False
```

**Issue**: Memory usage spikes
```python
# Debug: Monitor memory usage
import psutil
import gc

def monitor_memory():
    process = psutil.Process()
    memory_info = process.memory_info()
    print(f"Memory usage: {memory_info.rss / 1024 / 1024:.2f} MB")
    
    # Force garbage collection if needed
    if memory_info.rss > 1024 * 1024 * 1024:  # 1GB
        gc.collect()
        print("Garbage collection triggered")
```

---

### **15. Future Enhancements**

#### **Planned Technical Improvements**
1. **Distributed Processing**: Apache Spark integration for large-scale data processing
2. **Real-time Streaming**: Apache Kafka integration for real-time data ingestion
3. **Model Serving**: TensorFlow Serving or TorchServe for production model deployment
4. **Advanced ML**: Transformer-based models for better sequence modeling
5. **Multi-modal Detection**: Integration with log data and network metrics
6. **AutoML**: Automated hyperparameter tuning and model selection

#### **Scalability Roadmap**
- **Phase 1**: Current single-instance deployment (1000+ pods)
- **Phase 2**: Horizontal scaling with load balancing (10,000+ pods)
- **Phase 3**: Distributed processing with Spark (100,000+ pods)
- **Phase 4**: Multi-region deployment with data replication

---

This technical deep-dive document provides engineering teams with comprehensive understanding of the system architecture, implementation details, and operational considerations. It serves as both a reference guide and a foundation for further development and optimization.
