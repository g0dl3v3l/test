#!/bin/bash

# Backend Startup Script for Anomaly Detector
# This script sets up the Python environment and starts the FastAPI backend

set -e  # Exit on any error

echo "🚀 Starting Anomaly Detector Backend..."

# Check if we're in the right directory
if [ ! -d "Anomaly_Detector_backend" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    echo "   Expected to find 'Anomaly_Detector_backend' directory"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Error: Virtual environment not found. Please run setup first:"
    echo "   python3.11 -m venv .venv"
    echo "   source .venv/bin/activate"
    echo "   pip install -r Anomaly_Detector_backend/requirements.txt"
    exit 1
fi

# Activate virtual environment
echo "📦 Activating virtual environment..."
source .venv/bin/activate

# Set environment variables
echo "🔧 Setting environment variables..."


# Kill any existing backend processes
echo "🧹 Cleaning up existing backend processes..."
pkill -f uvicorn || true
sleep 2

# Change to backend directory
cd Anomaly_Detector_backend/AnomalyzerAPI

# Start the backend server
echo "🌟 Starting FastAPI backend server..."
echo "   Backend will be available at: http://127.0.0.1:8000"
echo "   API Documentation: http://127.0.0.1:8000/docs"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
