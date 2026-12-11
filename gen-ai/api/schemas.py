from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ReviewIn(BaseModel):
    text: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        examples=["Baksonya enak banget tapi tempatnya panas dan pelayanannya lama"],
    )
    min_confidence: float | None = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Jika diisi, label positive/negative dengan skor di bawah ambang dilabeli 'uncertain'.",
    )

    @field_validator("text", mode="before")
    @classmethod
    def strip_and_check_blank(cls, v):
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError("Teks ulasan tidak boleh kosong.")
            return stripped
        return v


class BatchIn(BaseModel):
    texts: list[str] = Field(..., min_length=1, max_length=500)
    min_confidence: float | None = Field(None, ge=0.0, le=1.0)

    @field_validator("texts")
    @classmethod
    def clean_texts(cls, v):
        cleaned = []
        for idx, t in enumerate(v):
            stripped = t.strip()
            if not stripped:
                raise ValueError(f"Teks pada indeks {idx} tidak boleh kosong.")
            if len(stripped) < 3:
                raise ValueError(f"Teks pada indeks {idx} minimal 3 karakter.")
            if len(stripped) > 2000:
                raise ValueError(f"Teks pada indeks {idx} maksimal 2000 karakter.")
            cleaned.append(stripped)
        return cleaned


class AspectResult(BaseModel):
    label: str = Field(
        ..., description="negative | not_mentioned | positive | uncertain"
    )
    confidence: float
    scores: dict[str, float]


class AspectResponse(BaseModel):
    text: str
    clean_text: str
    aspects: dict[str, AspectResult]


class SentimentResponse(AspectResponse):
    overall: str = Field(..., description="positive | negative | mixed | neutral")


class AspectSummary(BaseModel):
    positive: int
    negative: int
    not_mentioned: int
    uncertain: int
    positive_share: float | None


class SummaryResponse(BaseModel):
    total_reviews: int
    aspects: dict[str, AspectSummary]


class HealthResponse(BaseModel):
    status: str
    models_loaded: list[str]


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None


# -------------------- Generative chat (Task 4) --------------------

AspectName = Literal["rasa", "harga", "pelayanan", "tempat"]
TimeRangeName = Literal["all", "last_week", "last_month", "last_year"]

CHAT_INTENTS = (
    "tanya_sentimen",
    "minta_saran_bisnis",
    "analisis_kompetitor",
    "di_luar_konteks",
    "greeting",
    "help",
    "clarification",
)


class ChatIn(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        examples=["Bagaimana sentimen pelanggan soal harga?"],
    )
    aspect: AspectName | None = Field(
        None, description="Aspek: rasa/harga/pelayanan/tempat"
    )
    timeRange: TimeRangeName | None = Field(
        None, description="Rentang waktu: all | last_week | last_month | last_year"
    )

    @field_validator("question", mode="before")
    @classmethod
    def strip_and_check_blank(cls, v):
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError("Pertanyaan tidak boleh kosong.")
            return stripped
        return v


class ChatResponse(BaseModel):
    intent: str = Field(
        ...,
        description="tanya_sentimen | minta_saran_bisnis | analisis_kompetitor | di_luar_konteks",
    )
    answer: str
    evidence: list[dict] = Field(default_factory=list)
    cached: bool = False
    executiveSummary: str | None = None
    actionableRecommendations: list[str] = Field(default_factory=list)
    statistik: dict | None = None
    # ---- metadata retrieval / fallback (opsional, backward-compatible) ----
    evidence_source: str | None = None
    degraded: bool = False
    warnings: list[str] = Field(default_factory=list)
    retry_after_seconds: float | None = None
    fallback_used: bool = False
    fallback_provider: str | None = None
    fallback_attempted: bool = False
    # ---- suggested questions / capability hints ----
    suggested_questions: list[str] = Field(default_factory=list)


# -------------------- Chat feedback --------------------

class FeedbackIn(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        examples=["Bagaimana sentimen harga?"],
    )
    intent: str = Field(
        ...,
        description="Intent chatbot saat menjawab",
    )
    helpful: bool
    reason: str | None = Field(
        None,
        max_length=500,
        description="Alasan opsional (terbatas panjang)",
    )
    evidence_source: str | None = Field(None, description="Sumber bukti retrieval")
    degraded: bool = False
    fallback_used: bool = False

    @field_validator("helpful", mode="before")
    @classmethod
    def require_bool(cls, v):
        if not isinstance(v, bool):
            raise ValueError(  # noqa: TRY004 - Pydantic needs ValueError for 422
                "helpful wajib berupa boolean (true/false)."
            )
        return v

    @field_validator("question", mode="before")
    @classmethod
    def strip_and_check_blank_feedback(cls, v):
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError("Pertanyaan tidak boleh kosong.")
            return stripped
        return v


class FeedbackOut(BaseModel):
    ok: bool = True
    logged: bool = True
    message: str = "Feedback tersimpan."
