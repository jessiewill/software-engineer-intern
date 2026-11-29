"""Application entry point: app.main:app."""
from fastapi import FastAPI
from app.routers import batches, cases
from fastapi import HTTPException
from pymongo.errors import PyMongoError
from app.database import database

app = FastAPI(title="Securities Account Identity Verification")
app.include_router(batches.router)
app.include_router(cases.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/ready")
def ready():
    try:
        database.command("ping")
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        ) from exc

    return {"status": "ready"}