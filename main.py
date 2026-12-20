from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from groq import AsyncGroq, Groq
import hashlib
import inspect
import json
import logging
import os
import random
import re
import threading
import time
from collections import defaultdict
from dotenv import load_dotenv

load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("reviewai")

app = FastAPI(
    title="ReviewAI API",
    version="1.1.0",
    description="High-performance backend for generating authentic customer reviews using Groq LLMs"
)

# ─── CORS Configuration ───────────────────────────────────────
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*")
origins = [o.strip() for o in ALLOWED_ORIGINS.split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True if origins != ["*"] else False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Groq Client Configuration ────────────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
# AsyncGroq provides non-blocking async completion for high concurrency
client = AsyncGroq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
FALLBACK_GROQ_MODEL = os.getenv("FALLBACK_GROQ_MODEL", "openai/gpt-oss-20b")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "8192"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.8"))

# ─── Rate Limiter (In-Memory Sliding Window) ───────────────────
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "25"))
_rate_limit_records = defaultdict(list)

def is_rate_limited(ip: str) -> bool:
    """Check if an IP exceeded the allowed requests per minute."""
    if not ip or ip in ("testclient", "127.0.0.1", "localhost"):
        return False
    now = time.time()
    cutoff = now - 60
    history = [t for t in _rate_limit_records[ip] if t > cutoff]
    if len(history) >= RATE_LIMIT_PER_MINUTE:
        _rate_limit_records[ip] = history
        return True
    history.append(now)
    _rate_limit_records[ip] = history
    if len(_rate_limit_records) > 1000:
        stale_ips = [
            key for key, timestamps in _rate_limit_records.items()
            if not timestamps or timestamps[-1] <= cutoff
        ]
        for key in stale_ips:
            del _rate_limit_records[key]
    return False

# ─── Restaurant Context Store ─────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESTAURANT_DATA_FILE = os.path.join(BASE_DIR, "restaurant_data.json")
USED_REVIEWS_FILE = os.path.join(BASE_DIR, "used_reviews.json")
MAX_STORED_USED_REVIEWS = 5000
MIN_REVIEW_WORDS = 40
MAX_REVIEW_WORDS = 80

_used_reviews_lock = threading.Lock()
_used_review_hashes: list[str] = []
_used_review_hash_set: set[str] = set()


def _normalize_review_hash(text: str) -> str:
    """Compute a stable SHA-256 hash for review text ignoring case, spacing, and punctuation."""
    cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
    normalized = " ".join(cleaned.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _load_used_reviews() -> None:
    """Load persisted used-review hashes into memory on startup."""
    global _used_review_hashes, _used_review_hash_set
    if not os.path.exists(USED_REVIEWS_FILE):
        return
    try:
        with open(USED_REVIEWS_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            unique = []
            seen = set()
            for item in data[-MAX_STORED_USED_REVIEWS:]:
                if isinstance(item, str) and item and item not in seen:
                    seen.add(item)
                    unique.append(item)
            _used_review_hashes = unique
            _used_review_hash_set = seen
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not load used_reviews.json: %s", exc)


def mark_review_used(review_text: str) -> int:
    """Record a posted/copied review hash so future generations never repeat it."""
    review_hash = _normalize_review_hash(review_text)
    with _used_reviews_lock:
        if review_hash not in _used_review_hash_set:
            _used_review_hashes.append(review_hash)
            _used_review_hash_set.add(review_hash)
            if len(_used_review_hashes) > MAX_STORED_USED_REVIEWS:
                removed = _used_review_hashes.pop(0)
                _used_review_hash_set.discard(removed)
            try:
                with open(USED_REVIEWS_FILE, "w", encoding="utf-8") as fh:
                    json.dump(_used_review_hashes, fh)
            except OSError as exc:
                logger.warning("Could not persist used_reviews.json: %s", exc)
        return len(_used_review_hashes)


def is_review_used(review_text: str) -> bool:
    """Return True if a review matches a previously used review."""
    review_hash = _normalize_review_hash(review_text)
    with _used_reviews_lock:
        return review_hash in _used_review_hash_set


_load_used_reviews()

def load_restaurant_context(business_name: str = "") -> str:
    """Fetch stored restaurant profile and previous review summaries for prompt grounding."""
    if not os.path.exists(RESTAURANT_DATA_FILE):
        return ""
    try:
        with open(RESTAURANT_DATA_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not load restaurant_data.json: %s", exc)
        return ""

    if not isinstance(data, dict):
        return ""

    stored_name = str(data.get("business_name", "")).strip()
    if business_name and stored_name and stored_name.lower() != business_name.strip().lower():
        return ""

    lines = []
    highlights = data.get("highlights")
    if isinstance(highlights, dict):
        popular_items = highlights.get("popular_items")
        if isinstance(popular_items, list) and popular_items:
            lines.append(f"- Popular menu items: {', '.join(str(x) for x in popular_items)}")
        for key, label in (
            ("ambiance", "Ambiance"),
            ("service_style", "Service style"),
            ("price_positioning", "Pricing"),
        ):
            val = highlights.get(key)
            if val:
                lines.append(f"- {label}: {val}")

    prev_reviews = data.get("previous_reviews")
    if isinstance(prev_reviews, list) and prev_reviews:
        snippets = []
        for item in prev_reviews[:5]:
            if isinstance(item, dict) and item.get("summary"):
                rating_tag = f"{item['rating']}★" if item.get("rating") else "Past review"
                snippets.append(f"  * ({rating_tag}) {item['summary']}")
        if snippets:
            lines.append("- Previous customer review takeaways:\n" + "\n".join(snippets))

    return "\n".join(lines)

# ─── Request / Response Models ────────────────────────────────
class ReviewRequest(BaseModel):
    business_name: str = Field(..., example="Cafe TFC & Restro")
    location:      str = Field(..., example="Rajpur, Barwani, MP")
    business_type: str = Field(..., example="Cafe & Restaurant")
    experience:    str = Field(..., min_length=1, max_length=1000)
    rating:        int = Field(..., ge=1, le=5, example=4)
    language:      str = Field(default="auto", example="auto")  # auto | english | hindi | hinglish | any language
    count:         int = Field(default=30, ge=1, le=30)

    @field_validator("experience")
    @classmethod
    def strip_experience(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Experience note cannot be blank")
        return value

class ReviewResponse(BaseModel):
    status: str
    reviews: list[str] = Field(default_factory=list)
    rating:  int
    language: str
    message: str | None = None

class MarkUsedRequest(BaseModel):
    review: str = Field(..., min_length=1, max_length=2000)
    platform: str | None = Field(default=None)

    @field_validator("review")
    @classmethod
    def strip_review(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Review text cannot be blank")
        return value

class MarkUsedResponse(BaseModel):
    status: str
    used_count: int

# ─── Helpers ──────────────────────────────────────────────────
LANG_MAP = {
    "english":  "English",
    "hindi":    "Hindi (in Devanagari script)",
    "hinglish": "Hinglish (natural mix of Hindi and English in Roman script like Indians speak)"
}

HINGLISH_MARKERS = {
    "acha", "achha", "accha", "achi", "achhi", "acche", "aur",
    "badhiya", "badiya", "bahut", "bohot", "bhot", "bekar", "bhaiya", "bhai", "bhi", "bilkul",
    "ekdum", "ekdam", "gaya", "gayi", "gaye", "hai", "hain", "hota", "hoti", "hote",
    "hua", "hui", "hue", "jabardast", "zabardast", "jyada", "zyada", "kaafi", "kafi",
    "kharab", "khana", "khaana", "laga", "lagi", "lagta", "lazeez", "lekin",
    "mast", "mazaa", "maza", "mein", "nahi", "nhi", "paisa", "pasand",
    "sahi", "shandar", "shaandar", "swad", "swaad", "tha", "thi", "thoda", "thodi",
    "vasool", "wasool", "wala", "wali", "wale", "yaha", "yahan", "yeh",
}


def resolve_language(experience: str, requested_language: str) -> tuple[str, str]:
    """Resolve target output language and prompt instruction, supporting automatic detection."""
    req_lang = (requested_language or "auto").strip().lower()
    if req_lang and req_lang != "auto":
        return req_lang, LANG_MAP.get(req_lang, requested_language.strip())

    # Check for Devanagari or other non-Latin alphabetic scripts
    if any("\u0900" <= ch <= "\u097f" for ch in experience):
        return "hindi", "the exact same language and Devanagari script as the customer's short note (e.g. Hindi or Marathi)"

    if any(ord(ch) > 127 and ch.isalpha() for ch in experience):
        return "auto", "the exact same language and script as the customer's short note"

    tokens = set(re.findall(r"[a-zA-Z]+", experience.lower()))
    if tokens & HINGLISH_MARKERS:
        return "hinglish", "Hinglish (natural mix of Hindi and English in Roman script matching the customer's note)"

    return (
        "auto",
        "the EXACT same language and script as the customer's short note (if the note is in English, write in English; if the note is in Hinglish or any other Romanized language, write in that exact same language and Roman script)",
    )


VARIATION_ANGLES = (
    "Lead with what stood out first, then mention the overall vibe naturally.",
    "Write in a warm, everyday conversational style as if recommending to a friend.",
    "Keep sentences crisp and direct, focusing on the dining experience and atmosphere.",
    "Start with the visit context in Rajpur and weave in the specific highlight naturally.",
    "Highlight how the visit felt overall while staying strictly faithful to the short note.",
)


def build_prompt(req: ReviewRequest) -> str:
    _, lang_instruction = resolve_language(req.experience, req.language)
    restaurant_context = load_restaurant_context(req.business_name)
    variation_angle = random.choice(VARIATION_ANGLES)

    star_guidance = {
        1: "Sound strongly disappointed, highlighting what went wrong based on the customer's note without exaggerating unrelated areas.",
        2: "Sound somewhat disappointed, reflecting the customer's note honestly with a constructive tone.",
        3: "Sound balanced and realistic, mentioning what worked and what felt average based on the customer's note.",
        4: "Sound genuinely happy and appreciative, highlighting the positive points from the customer's note and the cafe's vibe.",
        5: "Sound warm and enthusiastic about the visit, focusing on the customer's note and the overall cafe experience."
    }

    context_block = ""
    if restaurant_context:
        context_block = f"""
Restaurant background & previous customer data (provided in English for factual reference only — use for authentic local context that aligns with the customer's note and {req.rating}-star rating, and translate/adapt facts into the target review language):
{restaurant_context}
"""

    return f"""You are a real Indian customer who just visited "{req.business_name}", a {req.business_type} in {req.location}.

Customer's short note:
{req.experience}
{context_block}
Write exactly {req.count} different first-person review drafts in {lang_instruction} for a {req.rating}-star experience.
Aim for 50-70 words per draft (every draft MUST stay strictly within {MIN_REVIEW_WORDS}-{MAX_REVIEW_WORDS} whitespace-separated words) and use 3-4 natural sentences.

Tone guidance for {req.rating} stars:
{star_guidance.get(req.rating, "")}

Rules:
- Language matching is mandatory: ALWAYS write every draft in {lang_instruction}. Even though the restaurant background above is in English, NEVER default back to English if the customer wrote in Hinglish, Hindi, or another language.
- Even when the customer's note is only 2-3 words (for example "food and staff" or "khana mast tha"), ALWAYS generate all {req.count} complete, natural reviews.
- Center every review on the customer's note and {req.rating}-star rating, and blend in relevant context from the restaurant background & previous customer data (such as ambiance, Rajpur location, service style, or cafe staples) so the review feels genuine and complete.
- Never contradict the customer's note or {req.rating}-star rating (if the note mentions a negative like "slow service", reflect that clearly and do not praise fast service).
- Do not invent specific staff names, fake prices, or personal events.
- Count words as whitespace-separated tokens and keep every draft strictly between {MIN_REVIEW_WORDS} and {MAX_REVIEW_WORDS} words.
- Vary opening lines, phrasing, and emphasis across all {req.count} drafts. {variation_angle}
- Use simple, natural human language without corporate clichés, hashtags, or emojis.

Respond ONLY with one JSON object:
{{"status":"ready","reviews":["review1","review2",...]}}
No explanation, no markdown, no backticks, no extra text."""

# ─── Routes ───────────────────────────────────────────────────
@app.get("/")
def root():
    index_file = os.path.join(BASE_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"status": "ReviewAI backend running 🚀"}

@app.get("/465615789_848662040684569_2552862254939855198_n.jpg")
def logo():
    logo_file = os.path.join(BASE_DIR, "465615789_848662040684569_2552862254939855198_n.jpg")
    if os.path.exists(logo_file):
        return FileResponse(logo_file)
    raise HTTPException(status_code=404, detail="Logo not found")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/mark-review-used", response_model=MarkUsedResponse)
def mark_used_endpoint(req: MarkUsedRequest):
    used_count = mark_review_used(req.review)
    return MarkUsedResponse(status="ok", used_count=used_count)

def _build_completion_kwargs(model_name: str, req: ReviewRequest) -> dict:
    """Build Groq chat completion kwargs, lowering reasoning overhead on gpt-oss models."""
    kwargs = {
        "model": model_name,
        "messages": [
            {
                "role": "system",
                "content": "You are a helpful assistant that generates realistic customer reviews. Always respond with valid JSON in the required schema."
            },
            {
                "role": "user",
                "content": build_prompt(req)
            }
        ],
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "response_format": {"type": "json_object"},
    }
    if "gpt-oss" in model_name:
        kwargs["extra_body"] = {"reasoning_effort": "low"}
    return kwargs


def _extract_valid_reviews(raw: str, requested_count: int) -> list[str]:
    """Parse and validate generated review drafts from model output."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```json").removesuffix("```").strip()

    payload = json.loads(cleaned)

    if isinstance(payload, list):
        reviews = payload
    elif isinstance(payload, dict) and payload.get("status") == "ready":
        reviews = payload.get("reviews")
    elif isinstance(payload, dict) and "reviews" in payload and isinstance(payload.get("reviews"), list) and payload.get("status") != "needs_more_details":
        reviews = payload["reviews"]
    else:
        raise ValueError("Model returned an invalid review list")

    if not isinstance(reviews, list):
        raise ValueError("Model returned an invalid review list")

    valid_reviews = [
        item.strip()
        for item in reviews
        if isinstance(item, str)
        and item.strip()
        and MIN_REVIEW_WORDS <= len(item.split()) <= MAX_REVIEW_WORDS
    ]

    if requested_count <= 5:
        if len(reviews) != requested_count or len(valid_reviews) != requested_count:
            raise ValueError("Model returned an invalid review list")

    fresh_reviews = []
    seen_hashes = set()
    for item in valid_reviews:
        item_hash = _normalize_review_hash(item)
        if item_hash in seen_hashes or is_review_used(item):
            continue
        seen_hashes.add(item_hash)
        fresh_reviews.append(item)

    if requested_count <= 5:
        if not fresh_reviews:
            raise ValueError("All generated reviews were already used")
        return fresh_reviews

    min_acceptable = max(5, int(requested_count * 0.5))
    if len(fresh_reviews) < min_acceptable:
        raise ValueError("Model returned too few fresh valid reviews")

    random.shuffle(fresh_reviews)
    return fresh_reviews[:requested_count]


@app.post("/generate-reviews", response_model=ReviewResponse)
async def generate_reviews(req: ReviewRequest, request: Request = None):
    # Rate limit check
    if request:
        forwarded_for = request.headers.get("x-forwarded-for", "")
        client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else (request.client.host if request.client else "")
        if is_rate_limited(client_ip):
            logger.warning(f"Rate limit exceeded for IP: {client_ip}")
            raise HTTPException(
                status_code=429,
                detail="Too many review generation requests. Please wait a moment and try again."
            )

    if client is None:
        raise HTTPException(
            status_code=500,
            detail="GROQ_API_KEY is missing. Add it to the .env file before using the API."
        )

    models_to_try = [GROQ_MODEL]
    if FALLBACK_GROQ_MODEL and FALLBACK_GROQ_MODEL != GROQ_MODEL:
        models_to_try.append(FALLBACK_GROQ_MODEL)

    last_error = None
    for model_name in models_to_try:
        try:
            # Supports both AsyncGroq and synchronous test mocks
            call = client.chat.completions.create(**_build_completion_kwargs(model_name, req))
            completion = await call if inspect.isawaitable(call) else call
            raw = (completion.choices[0].message.content or "").strip()
            if not raw:
                raise ValueError(f"Model {model_name} returned empty content")

            reviews = _extract_valid_reviews(raw, req.count)
            resolved_lang, _ = resolve_language(req.experience, req.language)
            return ReviewResponse(
                status="ready",
                reviews=reviews,
                rating=req.rating,
                language=resolved_lang,
                message=None,
            )
        except Exception as exc:
            last_error = exc
            logger.warning("Review generation attempt with %s failed: %s", model_name, exc)

    logger.exception("Review generation failed across all models", exc_info=last_error)
    raise HTTPException(
        status_code=502,
        detail="Review generation failed. Please try again.",
    ) from last_error
