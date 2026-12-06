import logging
import os
import secrets
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api.schemas import (AspectResponse, BatchIn, ErrorResponse, HealthResponse,
                         ReviewIn, SentimentResponse, SummaryResponse)
from src.predict import ModelRegistry

load_dotenv()
logger = logging.getLogger("gen-ai-api")

registry: ModelRegistry | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global registry
    if not os.getenv("API_KEY", "").strip():
        logger.warning("API_KEY tidak diset; autentikasi X-API-Key dinonaktifkan (mode dev).")
    try:
        registry = ModelRegistry()
        logger.info("Model dimuat: %s", registry.loaded_aspects)
    except Exception:
        logger.exception("Gagal memuat model")
        registry = None
    yield


app = FastAPI(
    title="Bakso Review Analysis API",
    description="Analisis sentimen berbasis aspek (rasa, tempat, harga, pelayanan) "
                "untuk ulasan pelanggan UMKM bakso.",
    version="1.0.0",
    lifespan=lifespan,
)


def verify_api_key(x_api_key: str | None = Header(default=None)):
    expected = os.getenv("API_KEY", "").strip()
    if not expected:  # mode dev: tanpa API_KEY di env, auth dimatikan
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="API key tidak valid atau tidak dikirim.")


def get_registry() -> ModelRegistry:
    if registry is None:
        raise HTTPException(status_code=503, detail="Model belum siap. Coba lagi sebentar.")
    return registry


def overall_label(aspects: dict) -> str:
    labels = [a["label"] for a in aspects.values()]
    pos, neg = labels.count("positive"), labels.count("negative")
    if pos and neg:
        return "mixed"
    if pos:
        return "positive"
    if neg:
        return "negative"
    return "neutral"


# ---- handler error dengan format seragam: {"error": ..., "detail": ...} ----
@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code,
                        content={"error": f"http_{exc.status_code}", "detail": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    msgs = [
        f"{'.'.join(str(p) for p in (e['loc'][1:] or e['loc']))}: {e['msg']}"
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422,
                        content={"error": "validation_error", "detail": "; ".join(msgs)})


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("Error tak terduga")
    return JSONResponse(status_code=500,
                        content={"error": "internal_error",
                                 "detail": "Terjadi kesalahan pada server."})


@app.get("/health", response_model=HealthResponse, tags=["system"],
         responses={503: {"model": HealthResponse}})
def health():
    if registry is None:
        return JSONResponse(status_code=503,
                            content={"status": "degraded", "models_loaded": []})
    return {"status": "ok", "models_loaded": registry.loaded_aspects}


_errors = {401: {"model": ErrorResponse}, 422: {"model": ErrorResponse},
           503: {"model": ErrorResponse}}


@app.post("/predict-aspect", response_model=AspectResponse, tags=["predict"],
          responses=_errors, dependencies=[Depends(verify_api_key)])
def predict_aspect(body: ReviewIn, reg: ModelRegistry = Depends(get_registry)):
    """Sentimen per aspek untuk satu ulasan."""
    return reg.analyze(body.text, body.min_confidence)


@app.post("/predict-sentiment", response_model=SentimentResponse, tags=["predict"],
          responses=_errors, dependencies=[Depends(verify_api_key)])
def predict_sentiment(body: ReviewIn, reg: ModelRegistry = Depends(get_registry)):
    """Sama seperti /predict-aspect, ditambah label keseluruhan (positive/negative/mixed/neutral)."""
    result = reg.analyze(body.text, body.min_confidence)
    result["overall"] = overall_label(result["aspects"])
    return result


@app.post("/summarize", response_model=SummaryResponse, tags=["predict"],
          responses=_errors, dependencies=[Depends(verify_api_key)])
def summarize(body: BatchIn, reg: ModelRegistry = Depends(get_registry)):
    """Agregat banyak ulasan per aspek (input statistik untuk fitur generatif)."""
    return reg.summarize(body.texts, body.min_confidence)
