
from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.datasets import router as dataset_router
from app.api.models import router as model_router

app = FastAPI(
    title="Predictive MLOps Platform",
    description="API backend for the Predictive MLOps Platform",
    version="1.0.0",
)

app.include_router(auth_router)
app.include_router(dataset_router)
app.include_router(model_router)

@app.get("/")
def home():
    return {
        "message": "Predictive MLOps Platform API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
