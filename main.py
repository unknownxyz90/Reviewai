from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from groq import Groq
import json
import logging
import os
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

app = FastAPI(title="ReviewAI Backend", version="1.0.0")

# CORS — frontend ko allow karo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Production me apna domain daalo
    allow_methods=["*"],
    allow_headers=["*"],
)

# Groq client
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# ─── Request / Response Models ────────────────────────────────
class ReviewRequest(BaseModel):
    business_name: str = Field(..., example="Atha")
    location:      str = Field(..., example="Rajendra Nagar, Indore")
    business_type: str = Field(..., example="Restaurant & Café")
    experience:    str = Field(..., min_length=1, max_length=1000)
    rating:        int = Field(..., ge=1, le=5, example=4)
    language:      str = Field(default="english", example="english")  # english | hindi | hinglish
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

# ─── Helpers ──────────────────────────────────────────────────
LANG_MAP = {
    "english":  "English",
    "hindi":    "Hindi",
    "hinglish": "Hinglish (natural mix of Hindi and English like Indians speak)"
}

SENTIMENT_MAP = {
    1: "very negative and disappointed",
    2: "somewhat negative and unimpressed",
    3: "neutral and average",
    4: "positive and happy",
    5: "very positive and highly enthusiastic"
}

def build_prompt(req: ReviewRequest) -> str:
    lang      = LANG_MAP.get(req.language, "English")

    star_guidance = {
        1: "Sound strongly disappointed but mention only details present in the customer's notes. If no problem is described, keep the criticism general.",
        2: "Sound somewhat disappointed but mention only details present in the customer's notes. Do not invent a problem.",
        3: "Sound balanced and honest, using only details from the customer's notes. Do not invent a positive or negative detail.",
        4: "Sound genuinely happy and refer only to positive details present in the customer's notes.",
        5: "Sound very enthusiastic but use only highlights explicitly present in the customer's notes."
    }

    return f"""You are a real Indian customer who just visited "{req.business_name}", a {req.business_type} in {req.location}.

Customer's actual visit notes:
{req.experience}

Write exactly {req.count} different first-person review drafts in {lang} for a {req.rating}-star experience.
Each draft must contain 100-120 words (counted as whitespace-separated tokens), inclusive, and use 4-6 natural sentences.

Tone guidance for {req.rating} stars:
{star_guidance.get(req.rating, "")}

Rules:
- Count words as whitespace-separated tokens and keep every draft within the requested 100-120-word range.
- If the notes are too sparse to write a natural, non-repetitive long review, return {{"status":"needs_more_details","reviews":[]}} instead of inventing details.
- Do not pad a draft with repeated phrases to reach the word-count range.
- Use only facts explicitly present in the customer's notes.
- Do not invent dishes, staff names, service events, amenities, prices, or other visit details.
- Vary wording and emphasis without adding unsupported facts.
- Use simple, natural language without corporate clichés, hashtags, or emojis.

Respond ONLY with one JSON object:
{{"status":"ready","reviews":["review1","review2",...]}}
OR
{{"status":"needs_more_details","reviews":[]}}
No explanation, no markdown, no backticks, no extra text."""

# ─── Routes ───────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "ReviewAI backend running 🚀"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/generate-reviews", response_model=ReviewResponse)
async def generate_reviews(req: ReviewRequest):
    if client is None:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY is missing. Add it to the .env file before using the API.")

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant that generates realistic customer reviews. Always respond with valid JSON in the required schema."
                },
                {
                    "role": "user",
                    "content": build_prompt(req)
                }
            ],
            temperature=0.8,
            max_tokens=8192,
        )

        raw = completion.choices[0].message.content.strip()

        if raw.startswith("```"):
            raw = raw.removeprefix("```json").removesuffix("```").strip()

        payload = json.loads(raw)

        if isinstance(payload, list):
            reviews = payload
            status = "ready"
        elif isinstance(payload, dict) and payload.get("status") == "needs_more_details":
            if payload.get("reviews") is not None and payload.get("reviews") != []:
                raise ValueError("Model returned invalid needs_more_details payload")
            return ReviewResponse(
                status="needs_more_details",
                reviews=[],
                rating=req.rating,
                language=req.language,
                message="Please add a few details about your visit, such as what you ordered, how it tasted, or what stood out about the service."
            )
        elif isinstance(payload, dict) and payload.get("status") == "ready":
            reviews = payload.get("reviews")
            status = "ready"
        elif isinstance(payload, dict) and "reviews" in payload and isinstance(payload.get("reviews"), list):
            reviews = payload["reviews"]
            status = "ready"
        else:
            raise ValueError("Model returned an invalid review list")

        if not isinstance(reviews, list) or len(reviews) != req.count or any(not isinstance(item, str) or not item.strip() for item in reviews):
            raise ValueError("Model returned an invalid review list")

        if any(not 100 <= len(item.split()) <= 120 for item in reviews):
            raise ValueError("Model returned an invalid review list")

        return ReviewResponse(
            status=status,
            reviews=[item.strip() for item in reviews],
            rating=req.rating,
            language=req.language,
            message=None,
        )

    except Exception as e:
        logger.exception("Review generation failed")
        raise HTTPException(
            status_code=502,
            detail="Review generation failed. Please try again.",
        ) from e