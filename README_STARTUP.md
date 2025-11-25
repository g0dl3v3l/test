# Anomaly Detector - Startup Guide

This guide explains how to start the Anomaly Detector application using the provided startup scripts.

## Quick Start

### 1. First Time Setup
```bash
./setup.sh
```
This script will:
- Check Python 3.11 and Node.js installation
- Create Python virtual environment
- Install all dependencies (Python and Node.js)
- Make all scripts executable

### 2. Start the Application
```bash
./start_all.sh
```
This will start both backend and frontend services.

## Individual Service Scripts

### Backend Only
```bash
./start_backend.sh
```
- Starts the FastAPI backend server
- Available at: http://127.0.0.1:8000
- API Documentation: http://127.0.0.1:8000/docs

### Frontend Only
```bash
./start_frontend.sh
```
- Starts the React Vite development server
- Available at: http://localhost:3001 (or check terminal output)

## Manual Setup (Alternative)

If you prefer to set up manually:

### Backend Setup
```bash
# Create virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r Anomaly_Detector_backend/requirements.txt

# Set environment variables
export AWS_ACCESS_KEY_ID=AKIA47CRWOYBXJ3KBXP6
export AWS_SECRET_ACCESS_KEY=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
export AWS_DEFAULT_REGION=us-east-1
export PYTHONPATH=/Users/mohitpundir/Documents/SRE-Agent/anamoly_detector/Accion_SRE_AI_ACCLR-feat-ai-engine-light/Anomaly_Detector_backend

# Start backend
cd Anomaly_Detector_backend/AnomalyzerAPI
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

## Configuration

### Backend Configuration
- **Data Period**: 2 hours (configurable in `Anomaly_Detector_backend/AnomalyzerAPI/app/config.py`)
- **Threshold**: 0.90 (90th percentile, configurable in `Anomaly_Detector_backend/kcad/configs/baseline.yaml`)
- **S3 Bucket**: breeze-thanos-metrics
- **S3 Prefix**: metrics/

### Frontend Configuration
- **API Base URL**: http://127.0.0.1:8000
- **Data Period**: 2 hours (matches backend)

## Troubleshooting

### Port Already in Use
If you get "Address already in use" errors:
```bash
# Kill existing processes
pkill -f uvicorn
pkill -f vite
```

### Python Version Issues
Make sure you have Python 3.11:
```bash
python3.11 --version
# If not installed: brew install python@3.11
```

### Node.js Issues
Make sure you have Node.js installed:
```bash
node --version
# If not installed: brew install node
```

### Missing Dependencies
Run the setup script again:
```bash
./setup.sh
```

## Application URLs

- **Frontend**: http://localhost:3001
- **Backend API**: http://127.0.0.1:8000
- **API Documentation**: http://127.0.0.1:8000/docs
- **Health Check**: http://127.0.0.1:8000/health

## Features

- **Real-time Anomaly Detection**: LSTM-VAE model processing Kubernetes metrics
- **S3 Integration**: Direct data reading from AWS S3
- **Interactive Dashboard**: React frontend with pod status visualization
- **Episode Analysis**: Detailed anomaly episode breakdown
- **Configurable Thresholds**: Adjustable sensitivity levels

