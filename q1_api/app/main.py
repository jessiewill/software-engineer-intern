"""Application entry point: app.main:app."""
from fastapi import FastAPI

from app.routers import batches, cases

app = FastAPI(title="Securities Account Identity Verification")
app.include_router(batches.router)
app.include_router(cases.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
