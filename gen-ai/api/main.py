import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Annotated, Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from api.rate_limit import check_rate_limit
from api.schemas import (
    AspectResponse,
    BatchIn,
    ChatIn,
    ChatResponse,
    ErrorResponse,
    FeedbackIn,
    FeedbackOut,
    HealthResponse,
    ReviewIn,
    SentimentResponse,
    SummaryResponse,
)
from generative.cache import ResponseCache
from generative.db import filter_kompetitor, filter_lintang, load_dummy_reviews
from generative.errors import (
    LLMError,
    LLMInvalidInputError,
    LLMNotConfiguredError,
    LLMQuotaExceededError,
    LLMTimeoutError,
)
from generative.feedback import append_feedback_event, question_hash
from generative.insight import generate_insight
from generative.metrics import get_metrics_registry
from generative.router import (
    CLARIFICATION_MESSAGE,
    DI_LUAR_KONTEKS,
    classify_intent,
    infer_aspect,
    is_ambiguous,
    is_greeting,
    is_help_request,
)
from src.predict import ModelRegistry

load_dotenv()
logger = logging.getLogger("gen-ai-api")

registry: ModelRegistry | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global registry
    if not os.getenv("API_KEY", "").strip():
        logger.warning(
            "API_KEY tidak diset; autentikasi X-API-Key dinonaktifkan (mode dev)."
        )
    if not hasattr(app.state, "llm_transport"):
        # provider nyata Gemini (utama)/Groq (cadangan); key dari `.env`.
        from generative.llm import default_transport

        app.state.llm_transport = default_transport
    app.state.llm_cache = ResponseCache()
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


def _custom_openapi():
    """OpenAPI kustom: tambah security scheme X-API-Key supaya Swagger UI punya tombol Authorize."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        description=app.description,
        version=app.version,
        routes=app.routes,
    )
    schema.setdefault("components", {})["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
            "description": "Nilai API_KEY layanan Gen-AI. Wajib bila API_KEY diset di env; kosongkan bila mode dev (auth mati).",
        }
    }
    # Semua endpoint butuh X-API-Key KECUALI /health (public)
    for path, item in schema["paths"].items():
        for method, op in item.items():
            if path != "/health":
                op["security"] = [{"ApiKeyAuth": []}]
    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = _custom_openapi


def verify_api_key(x_api_key: str | None = Header(default=None)):
    expected = os.getenv("API_KEY", "").strip()
    if not expected:  # mode dev: tanpa API_KEY di env, auth dimatikan
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=401, detail="API key tidak valid atau tidak dikirim."
        )


def get_registry() -> ModelRegistry:
    if registry is None:
        raise HTTPException(
            status_code=503, detail="Model belum siap. Coba lagi sebentar."
        )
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
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": f"http_{exc.status_code}", "detail": str(exc.detail)},
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    msgs = [
        f"{'.'.join(str(p) for p in (e['loc'][1:] or e['loc']))}: {e['msg']}"
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"error": "validation_error", "detail": "; ".join(msgs)},
    )


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    logger.exception("Error tak terduga")
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "detail": "Terjadi kesalahan pada server."},
    )


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["system"],
    responses={503: {"model": HealthResponse}},
)
def health():
    if registry is None:
        return JSONResponse(
            status_code=503, content={"status": "degraded", "models_loaded": []}
        )
    return {"status": "ok", "models_loaded": registry.loaded_aspects}


_errors: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


@app.post(
    "/predict-aspect",
    response_model=AspectResponse,
    tags=["predict"],
    responses=_errors,
    dependencies=[Depends(verify_api_key)],
)
def predict_aspect(
    body: ReviewIn, reg: Annotated[ModelRegistry, Depends(get_registry)]
):
    """Sentimen per aspek untuk satu ulasan."""
    return reg.analyze(body.text, body.min_confidence)


@app.post(
    "/predict-sentiment",
    response_model=SentimentResponse,
    tags=["predict"],
    responses=_errors,
    dependencies=[Depends(verify_api_key)],
)
def predict_sentiment(
    body: ReviewIn, reg: Annotated[ModelRegistry, Depends(get_registry)]
):
    """Sama seperti /predict-aspect, ditambah label keseluruhan (positive/negative/mixed/neutral)."""
    result = reg.analyze(body.text, body.min_confidence)
    result["overall"] = overall_label(result["aspects"])
    return result


@app.post(
    "/summarize",
    response_model=SummaryResponse,
    tags=["predict"],
    responses=_errors,
    dependencies=[Depends(verify_api_key)],
)
def summarize(body: BatchIn, reg: Annotated[ModelRegistry, Depends(get_registry)]):
    """Agregat banyak ulasan per aspek (input statistik untuk fitur generatif)."""
    return reg.summarize(body.texts, body.min_confidence)


# -------------------- Generative chat --------------------

_OOC_ANSWER = (
    "Maaf, saya hanya bisa membantu pertanyaan seputar Lintang Bakso dan ulasan "
    "pelanggannya (rasa, harga, pelayanan, tempat, sentimen, saran bisnis, atau "
    "perbandingan dengan kompetitor berdasarkan ulasan). Pertanyaan di luar konteks "
    "itu tidak bisa saya jawab."
)

_LLM_TIMEOUT_MSG = (
    "Layanan AI sedang sibuk, mohon tunggu sebentar atau coba lagi nanti."
)
_LLM_QUOTA_MSG = "Kuota AI habis saat ini, coba lagi nanti."

_GREETING_CAPABILITIES = (
    "- Sentimen pelanggan: rasa, harga, pelayanan, tempat",
    "- Saran bisnis berdasarkan ulasan pelanggan",
    "- Perbandingan dengan kompetitor",
    "- Ringkasan dan rekomendasi tindakan",
)

_SUGGESTIONS_GREETING_HELP = (
    "Bagaimana sentimen pelanggan soal harga?",
    "Apa yang perlu saya perbaiki dari pelayanan?",
    "Bandingkan Lintang Bakso dengan Mas Roy.",
    "Apa saran bisnis berdasarkan ulasan pelanggan?",
)

_SUGGESTIONS_BY_INTENT: dict[str, list[str]] = {
    "greeting": list(_SUGGESTIONS_GREETING_HELP),
    "help": list(_SUGGESTIONS_GREETING_HELP),
    "tanya_sentimen": [
        "Bagaimana sentimen pelanggan soal harga?",
        "Aspek apa yang paling banyak dikeluhkan?",
        "Bagaimana sentimen pelayanan vs rasa?",
    ],
    "minta_saran_bisnis": [
        "Apa yang perlu saya perbaiki dari pelayanan?",
        "Apa saran promosi berdasarkan ulasan?",
        "Langkah apa yang paling berdampak?",
    ],
    "analisis_kompetitor": [
        "Bandingkan Lintang Bakso dengan Mas Roy.",
        "Apa keunggulan kita dibanding kompetitor?",
        "Apa yang harus saya perbaiki dibanding kompetitor?",
    ],
    DI_LUAR_KONTEKS: list(_SUGGESTIONS_GREETING_HELP),
    "clarification": [
        "Bagaimana sentimen pelanggan soal harga?",
        "Apa yang perlu saya perbaiki dari pelayanan?",
        "Bandingkan Lintang Bakso dengan Mas Roy.",
    ],
}


def _suggestions_for_intent(intent: str) -> list[str]:
    """Contoh pertanyaan untuk frontend; tanpa LLM."""
    return list(_SUGGESTIONS_BY_INTENT.get(intent, list(_SUGGESTIONS_GREETING_HELP)))


def _greeting_answer(question: str) -> str:
    text = question.lower()
    if "assalam" in text:
        opener = "Waalaikumsalam"
    elif "selamat" in text:
        match = re.search(r"selamat\s+(\w+)", text)
        opener = match.group(0).capitalize() if match else "Selamat"
    else:
        opener = "Halo"
    lines = [f"{opener}!"]
    lines.append(
        "Halo, ada yang bisa dibantu? Deskripsi: bisa tanya soal rasa, harga, "
        "pelayanan, tempat, sentimen, saran bisnis, atau perbandingan kompetitor."
    )
    lines.append("Saya asisten analisis ulasan untuk Lintang Bakso. Saya bisa membantu:")
    lines.extend(_GREETING_CAPABILITIES)
    lines.append("Saya hanya menjawab pertanyaan seputar Lintang Bakso dan ulasan pelanggannya.")
    lines.append("Contoh: \"Bagaimana sentimen pelanggan soal harga?\"")
    return "\n".join(lines)


def _help_answer() -> str:
    lines = ["Ada yang bisa saya bantu? Ini kemampuan chatbot Lintang Bakso:"]
    lines.extend(_GREETING_CAPABILITIES)
    lines.append(
        "Saya hanya menjawab pertanyaan seputar Lintang Bakso dan ulasan pelanggannya."
    )
    return "\n".join(lines)


_UNANSWERED_SOURCES = {"no_match", "keyword_fallback_no_match"}


def _log_unanswered(
    *,
    question: str,
    intent: str,
    evidence_source: str | None,
    degraded: bool = False,
    fallback_used: bool = False,
) -> None:
    """Catat pertanyaan tidak terjawab (hash saja, tanpa teks mentah)."""
    if evidence_source not in _UNANSWERED_SOURCES:
        return
    append_feedback_event(
        {
            "event": "unanswered",
            "question_hash": question_hash(question),
            "intent": intent,
            "evidence_source": evidence_source,
            "degraded": degraded,
            "fallback_used": fallback_used,
        }
    )
    get_metrics_registry().increment("unanswered_total")


def _evidence_items(reviews, limit: int = 8) -> list[dict]:
    """Ekstrak cuplikan bukti ulasan terstruktur."""
    items: list[dict] = []
    for review in reviews:
        if len(items) >= limit:
            break
        text = str(review.get("review") or review.get("review_text") or "").strip()
        if not text:
            continue
        aspek = [
            a
            for a in ("rasa", "harga", "pelayanan", "tempat")
            if str(review.get(a) or "").strip().lower()
            in ("positive", "negative", "positif", "negatif")
        ]
        sentimen = str(review.get("sentiment") or "").strip().lower()
        if sentimen not in ("positive", "negative"):
            sentimen = (
                "positive"
                if str(review.get("rating") or "0").strip() in ("4", "5")
                else "negative"
            )
        items.append(
            {
                "usaha": review.get("business_name") or review.get("place_name") or "",
                "ulasan": text,
                "sentimen": sentimen,
                "aspek": aspek,
            }
        )
    return items


@app.post(
    "/chat",
    response_model=ChatResponse,
    tags=["generative"],
    responses=_errors,
    dependencies=[Depends(verify_api_key), Depends(check_rate_limit)],
)
def chat(body: ChatIn, request: Request):
    """Chatbot Lintang Bakso: 4 intent, bukti ulasan, penanganan error LLM + caching.

    Intent diarahkan oleh `generative.router`. Untuk intent di luar konteks,
    ditolak sopan tanpa memanggil LLM. Untuk intent in-konteks, statistik dummy/DB
    + bukti ulasan disisipkan ke prompt terstruktur lalu LLM memanggil.
    """
    metrics = get_metrics_registry()
    metrics.increment("chat_requests_total")
    started = time.perf_counter()
    intent_label = "unknown"
    status_label = "ok"

    try:
        response = _chat_impl(body, request)
        intent_label = getattr(response, "intent", None) or "unknown"
        metrics.increment("chat_intent_total")  # generic; no per-PII labels
        metrics.increment(f"intent_{intent_label}_total")  # bounded intent name
        if getattr(response, "cached", False):
            metrics.increment("cache_hits_total")
        if getattr(response, "degraded", False):
            metrics.increment("retrieval_degraded_total")
        if getattr(response, "fallback_used", False):
            metrics.increment("llm_fallback_total")
        if getattr(response, "fallback_attempted", False):
            metrics.increment("llm_fallback_attempted_total")
        evidence_source = getattr(response, "evidence_source", None) or ""
        if evidence_source in {"semantic_chroma"}:
            metrics.increment("retrieval_semantic_total")
        elif evidence_source.startswith("keyword_fallback"):
            metrics.increment("retrieval_keyword_total")
        elif evidence_source == "no_match":
            metrics.increment("retrieval_no_match_total")
        elif evidence_source == "keyword_fallback_no_match":
            metrics.increment("retrieval_keyword_total")
            metrics.increment("retrieval_no_match_total")
        return response
    except HTTPException as exc:
        status_label = f"http_{exc.status_code}"
        metrics.increment("chat_errors_total")
        metrics.increment(f"chat_error_{status_label}_total")
        raise
    except Exception:
        status_label = "internal_error"
        metrics.increment("chat_errors_total")
        metrics.increment("chat_error_internal_total")
        raise
    finally:
        elapsed = time.perf_counter() - started
        metrics.observe_latency("chat_request_latency_seconds", elapsed)
        metrics.increment(f"chat_status_{status_label}_total")


def _chat_impl(body: ChatIn, request: Request):
    """Chat implementation called by metric-instrumented chat()."""
    # ---- shortcut sapaan & bantuan (tanpa LLM / retrieval / cache) ----
    if is_greeting(body.question):
        return ChatResponse(
            intent="greeting",
            answer=_greeting_answer(body.question),
            evidence=[],
            cached=False,
            executiveSummary=None,
            actionableRecommendations=[],
            suggested_questions=_suggestions_for_intent("greeting"),
        )
    if is_help_request(body.question):
        return ChatResponse(
            intent="help",
            answer=_help_answer(),
            evidence=[],
            cached=False,
            executiveSummary=None,
            actionableRecommendations=[],
            suggested_questions=_suggestions_for_intent("help"),
        )

    # Klarifikasi pertanyaan ambigu
    if is_ambiguous(body.question):
        return ChatResponse(
            intent="clarification",
            answer=CLARIFICATION_MESSAGE,
            evidence=[],
            cached=False,
            executiveSummary=None,
            actionableRecommendations=[],
            suggested_questions=_suggestions_for_intent("clarification"),
        )

    intent = classify_intent(body.question)
    if intent == DI_LUAR_KONTEKS:
        return ChatResponse(
            intent=DI_LUAR_KONTEKS,
            answer=_OOC_ANSWER,
            evidence=[],
            cached=False,
            evidence_source="not_applicable",
            suggested_questions=_suggestions_for_intent(DI_LUAR_KONTEKS),
        )

    # ---- data ulasan (DB belum siap -> dummy CSV dari gen-ai/datasets) ----
    all_reviews = load_dummy_reviews("all")
    lintang_reviews = filter_lintang(all_reviews)
    kompetitor_reviews = filter_kompetitor(all_reviews)

    if intent == "analisis_kompetitor":
        reviews = all_reviews
    else:
        reviews = lintang_reviews

    aspect = body.aspect or infer_aspect(body.question) or "semua aspek"
    time_range = body.timeRange or "all"

    transport = getattr(request.app.state, "llm_transport", None)
    cache = getattr(request.app.state, "llm_cache", None)

    try:
        insight = generate_insight(
            intent=intent,
            question=body.question,
            reviews=reviews,
            business_name="Lintang Bakso",
            aspect=aspect,
            time_range=time_range,
            transport=transport,
            cache=cache,
        )
    except LLMInvalidInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMQuotaExceededError as exc:
        raise HTTPException(status_code=503, detail=_LLM_QUOTA_MSG) from exc
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=503, detail=_LLM_TIMEOUT_MSG) from exc
    except LLMNotConfiguredError as exc:
        raise HTTPException(
            status_code=503,
            detail="Layanan AI belum dikonfigurasi. Isi API key LLM atau aktifkan provider.",
        ) from exc
    except LLMError as exc:
        raise HTTPException(
            status_code=503,
            detail="Gagal memanggil LLM. Silakan coba lagi nanti.",
        ) from exc

    evidence = insight.get("evidence", _evidence_items(reviews, limit=8))
    executive_summary = insight.get("executiveSummary", "")
    actionable = insight.get("actionableRecommendations", []) or []

    # Log pertanyaan tidak terjawab (hash + metadata saja)
    _log_unanswered(
        question=body.question,
        intent=intent,
        evidence_source=insight.get("evidence_source"),
        degraded=bool(insight.get("degraded", False)),
        fallback_used=bool(insight.get("fallback_used", False)),
    )

    return ChatResponse(
        intent=intent,
        answer=executive_summary,
        evidence=evidence,
        cached=bool(insight.get("cached", False)),
        executiveSummary=executive_summary,
        actionableRecommendations=actionable,
        statistik=insight.get("statistik"),
        evidence_source=insight.get("evidence_source"),
        degraded=bool(insight.get("degraded", False)),
        warnings=list(insight.get("warnings") or []),
        retry_after_seconds=insight.get("retry_after_seconds"),
        fallback_used=bool(insight.get("fallback_used", False)),
        fallback_provider=insight.get("fallback_provider"),
        fallback_attempted=bool(insight.get("fallback_attempted", False)),
        suggested_questions=_suggestions_for_intent(intent),
    )


@app.post(
    "/chat/feedback",
    response_model=FeedbackOut,
    tags=["generative"],
    responses=_errors,
    dependencies=[Depends(verify_api_key)],
)
def chat_feedback(body: FeedbackIn):
    """Terima feedback 👍/👎 dan alasan singkat; log aman tanpa PII."""
    logged = append_feedback_event(
        {
            "event": "feedback",
            "question_hash": question_hash(body.question),
            "intent": body.intent,
            "helpful": body.helpful,
            "reason": body.reason,
            "evidence_source": body.evidence_source,
            "degraded": body.degraded,
            "fallback_used": body.fallback_used,
        }
    )
    metrics = get_metrics_registry()
    metrics.increment("feedback_total")
    metrics.increment("feedback_helpful_total" if body.helpful else "feedback_unhelpful_total")
    if not logged:
        metrics.increment("feedback_log_failed_total")
    return FeedbackOut(ok=True, logged=logged)


@app.get("/metrics", tags=["system"], dependencies=[Depends(verify_api_key)])
def metrics():
    """Snapshot in-memory metrics (membutuhkan X-API-Key bila API_KEY diset)."""
    return get_metrics_registry().snapshot()
