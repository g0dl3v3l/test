#!/bin/bash

# Master Startup Script for Anomaly Detector
# This script starts both backend and frontend services

set -e  # Exit on any error

echo "🚀 Starting Anomaly Detector - Full Stack Application"
echo "=================================================="

# Check if we're in the right directory
if [ ! -d "Anomaly_Detector_backend" ] || [ ! -d "frontend" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    echo "   Expected to find both 'Anomaly_Detector_backend' and 'frontend' directories"
    exit 1
fi

# Function to cleanup processes on exit
cleanup() {
    echo ""
    echo "🛑 Shutting down services..."
    pkill -f uvicorn || true
    pkill -f vite || true
    echo "✅ All services stopped"
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Start backend in background
echo "📡 Starting Backend Service..."
./start_backend.sh &
BACKEND_PID=$!

# Wait a moment for backend to start
sleep 5

# Start frontend in background
echo "🎨 Starting Frontend Service..."
./start_frontend.sh &
FRONTEND_PID=$!

echo ""
echo "✅ Both services are starting up!"
echo ""
echo "📡 Backend:  http://127.0.0.1:8000"
echo "📚 API Docs: http://127.0.0.1:8000/docs"
echo "🎨 Frontend: http://localhost:3001 (or check terminal output)"
echo ""
echo "Press Ctrl+C to stop all services"
echo ""

# Wait for both processes
wait $BACKEND_PID $FRONTEND_PID
