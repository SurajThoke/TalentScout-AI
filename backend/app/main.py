from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings

settings = Settings()
app = FastAPI(title="TalentScout AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(url).rstrip("/") for url in settings.allowed_origins],
    allow_methods=["GET"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
