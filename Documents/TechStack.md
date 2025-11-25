I'll analyze the project to create a comprehensive tech stack overview. Let me examine the codebase to identify all the technologies used.


[7 tools called]

Now I have a comprehensive view of the tech stack. Let me create a detailed breakdown:

# 🚀 **Anomaly Detector - Complete Tech Stack**

## **📊 Core Technology Categories**

### **🔧 Backend Technologies**

#### **Web Framework & API**
- **FastAPI** (0.116.1) - Modern, fast web framework for building APIs
- **Uvicorn** (0.35.0) - ASGI server for running FastAPI applications
- **Pydantic** (2.11.7) - Data validation and settings management

#### **Machine Learning & Data Science**
- **PyTorch** (2.5.1) - Deep learning framework for LSTM-VAE model
- **scikit-learn** (1.7.1) - Traditional ML algorithms
  - LogisticRegression
  - SGDClassifier  
  - DecisionTreeClassifier
  - IsolationForest
- **NumPy** (2.3.2) - Numerical computing
- **Pandas** (2.3.1) - Data manipulation and analysis
- **SciPy** (1.16.1) - Scientific computing

#### **Data Processing & Storage**
- **PyArrow** (17.0.0) - Columnar data processing
- **FastParquet** (2024.11.0) - Parquet file format support
- **S3FS** (2024.6.1) - S3 filesystem interface
- **Boto3** (1.34.162) - AWS SDK for Python
- **Joblib** (1.4.2) - Model serialization and parallel processing

#### **Configuration & Environment**
- **Python-dotenv** (1.1.1) - Environment variable management
- **PyYAML** (6.0.2) - YAML configuration files
- **Typer** (0.16.0) - CLI framework

#### **Logging & Monitoring**
- **Loguru** (0.7.3) - Advanced logging
- **TQDM** (4.67.1) - Progress bars

#### **Hyperparameter Optimization**
- **Optuna** (4.4.0) - Hyperparameter optimization framework

### **🎨 Frontend Technologies**

#### **Core Framework**
- **React** (18.2.0) - JavaScript UI library
- **React DOM** (18.2.0) - React rendering
- **React Router DOM** (6.4.0) - Client-side routing

#### **Build Tools & Development**
- **Vite** (4.5.14) - Fast build tool and dev server
- **@vitejs/plugin-react** (4.6.0) - React plugin for Vite

#### **UI Components & Styling**
- **Material-UI (MUI)** (5.11.0) - React component library
  - @mui/material
  - @mui/icons-material
  - @mui/x-data-grid (5.17.0)
- **Emotion** (11.14.0) - CSS-in-JS styling
  - @emotion/react
  - @emotion/styled

#### **Data Visualization**
- **Recharts** (2.15.4) - Chart library for React

#### **HTTP Client**
- **Axios** (1.2.0) - HTTP client for API calls

### **🤖 Machine Learning Models**

#### **Deep Learning Models**
- **LSTM-VAE** (LSTM Variational Autoencoder) - Custom implementation for time series anomaly detection

#### **Traditional ML Models**
- **Logistic Regression** - Binary classification
- **SGD Classifier** - Stochastic Gradient Descent
- **Decision Tree Classifier** - Tree-based classification
- **Isolation Forest** - Unsupervised anomaly detection

### **☁️ Cloud & Infrastructure**

#### **AWS Services**
- **S3** - Object storage for metrics data
- **IAM** - Identity and access management

#### **Containerization**
- **Docker** - Containerization platform
  - Python 3.11-slim-bullseye (Backend)
  - Node.js 18-alpine (Frontend)

### **📁 Data Formats & Storage**

#### **File Formats**
- **Parquet** - Columnar data format for metrics
- **CSV** - Tabular data format
- **JSON** - Configuration and API data
- **YAML** - Configuration files
- **Joblib** - Model serialization

#### **Data Processing**
- **Long Format** → **Wide Format** conversion
- **Time Series Windows** - Sliding window generation
- **Feature Engineering** - Rolling statistics, percentage changes

### **🔧 Development Tools**

#### **Version Control**
- **Git** - Source code management

#### **Environment Management**
- **Python Virtual Environment** (.venv)
- **Node.js Package Manager** (npm)

#### **Scripts & Automation**
- **Bash Scripts** - Startup and setup automation
- **Makefile** - Build automation

### **📊 Data Sources & Integration**

#### **Kubernetes Metrics**
- **Pod CPU Usage** (cores)
- **Pod Memory Usage** (bytes)
- **Network I/O** (bytes per second)
- **Thanos** - Metrics collection system

#### **Real-time Processing**
- **Time Series Analysis** - 2-hour sliding windows
- **Anomaly Detection** - 90th percentile threshold
- **Episode Grouping** - Temporal anomaly clustering

### **🌐 API & Communication**

#### **REST API**
- **FastAPI** - Auto-generated OpenAPI documentation
- **CORS** - Cross-origin resource sharing
- **HTTP/HTTPS** - Communication protocols

#### **Data Exchange**
- **JSON** - API request/response format
- **Parquet** - Efficient data storage format

### **⚙️ Configuration Management**

#### **Environment Variables**
- AWS credentials
- S3 bucket configuration
- Model parameters
- API endpoints

#### **Configuration Files**
- **baseline.yaml** - Model thresholds and statistics
- **grid_search.yaml** - Hyperparameter search space
- **feature_list.json** - Feature definitions

## **🏗️ Architecture Overview**

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   React Frontend│    │  FastAPI Backend│    │   AWS S3        │
│   (Port 3001)   │◄──►│   (Port 8000)   │◄──►│   (Data Store)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │
         │                       ▼
         │              ┌─────────────────┐
         │              │  ML Models      │
         │              │  (LSTM-VAE,     │
         │              │   Sklearn)      │
         │              └─────────────────┘
         │
         ▼
┌─────────────────┐
│   Docker        │
│   Containers    │
└─────────────────┘
```

This comprehensive tech stack provides a robust, scalable solution for real-time Kubernetes anomaly detection with both traditional ML and deep learning capabilities, modern web interfaces, and cloud-native data processing.