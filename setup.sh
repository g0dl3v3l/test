#!/bin/bash

# Setup Script for Anomaly Detector
# This script sets up the development environment

set -e  # Exit on any error

echo "🔧 Setting up Anomaly Detector Development Environment"
echo "====================================================="

# Check if we're in the right directory
if [ ! -d "Anomaly_Detector_backend" ] || [ ! -d "frontend" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    echo "   Expected to find both 'Anomaly_Detector_backend' and 'frontend' directories"
    exit 1
fi

# Check Python version
echo "🐍 Checking Python version..."
if ! command -v python3.11 &> /dev/null; then
    echo "❌ Error: Python 3.11 is required but not found"
    echo "   Please install Python 3.11:"
    echo "   brew install python@3.11"
    exit 1
fi

PYTHON_VERSION=$(python3.11 --version)
echo "✅ Found: $PYTHON_VERSION"

# Check Node.js version
echo "📦 Checking Node.js version..."
if ! command -v node &> /dev/null; then
    echo "❌ Error: Node.js is required but not found"
    echo "   Please install Node.js:"
    echo "   brew install node"
    exit 1
fi

NODE_VERSION=$(node --version)
echo "✅ Found: $NODE_VERSION"

# Create virtual environment
echo "📦 Creating Python virtual environment..."
if [ -d ".venv" ]; then
    echo "   Virtual environment already exists, skipping..."
else
    python3.11 -m venv .venv
    echo "✅ Virtual environment created"
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source .venv/bin/activate

# Install Python dependencies
echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -r Anomaly_Detector_backend/requirements.txt
echo "✅ Python dependencies installed"

# Install Node.js dependencies
echo "📦 Installing Node.js dependencies..."
cd frontend
if [ -d "node_modules" ]; then
    echo "   Node modules already exist, skipping..."
else
    npm install
    echo "✅ Node.js dependencies installed"
fi
cd ..

# Make scripts executable
echo "🔧 Making scripts executable..."
chmod +x start_backend.sh
chmod +x start_frontend.sh
chmod +x start_all.sh
chmod +x setup.sh
echo "✅ Scripts made executable"

echo ""
echo "🎉 Setup completed successfully!"
echo ""
echo "To start the application:"
echo "  ./start_all.sh     - Start both backend and frontend"
echo "  ./start_backend.sh - Start only backend"
echo "  ./start_frontend.sh - Start only frontend"
echo ""
echo "Backend will be available at: http://127.0.0.1:8000"
echo "Frontend will be available at: http://localhost:3001"
echo "API Documentation: http://127.0.0.1:8000/docs"
