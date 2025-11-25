# app/main.py
import logging
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
load_dotenv()
from fastapi import FastAPI
from app.routers.data import router as data_router
from app.routers.train import router as train_router
from app.routers.transfom import router as transform_router
from app.routers import simulation
from app.routers.inference import router as inference_router
from app.routers.anomalous_pods import router as pods_router
from app.routers.model import router as model_router
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="AnomalyzerAPI",
    version="0.1.0",
    description="API for anomaly-detection data pipelines"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://anomalyzer.accionbreeze.com",
        "http://127.0.0.1:3000",
        "http://192.168.1.19:3000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://localhost:3000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(data_router)
app.include_router(train_router)
app.include_router(simulation.router)
app.include_router(transform_router)
app.include_router(inference_router)    
app.include_router(pods_router)  
app.include_router(model_router)
