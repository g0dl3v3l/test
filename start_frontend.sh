#!/bin/bash

# Frontend Startup Script for Anomaly Detector
# This script starts the React Vite development server

set -e  # Exit on any error

echo "🚀 Starting Anomaly Detector Frontend..."

# Check if we're in the right directory
if [ ! -d "frontend" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    echo "   Expected to find 'frontend' directory"
    exit 1
fi

# Check if node_modules exists
if [ ! -d "frontend/node_modules" ]; then
    echo "❌ Error: Node modules not found. Please install dependencies first:"
    echo "   cd frontend"
    echo "   npm install"
    exit 1
fi

# Change to frontend directory
cd frontend

# Kill any existing frontend processes
echo "🧹 Cleaning up existing frontend processes..."
pkill -f "vite" || true
sleep 2

# Start the frontend development server
echo "🌟 Starting React Vite development server..."
echo "   Frontend will be available at: http://localhost:3001"
echo "   (or check terminal output for the actual port)"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

npm run dev
