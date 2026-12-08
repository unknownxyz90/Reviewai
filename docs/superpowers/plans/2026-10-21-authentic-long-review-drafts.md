# Authentic Long Review Drafts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a grounded, mobile-friendly review-generation flow that creates 30 authentic 100–120 word drafts from customer notes or asks for more detail when the notes are too thin.

**Architecture:** The backend will enforce a structured `ready`/`needs_more_details` response contract, validate exact word-count and review-count rules, and preserve the customer’s original notes in the generation prompt. The frontend will keep the existing flow but handle sparse-note responses by leaving notes editable, while the selected draft editor and cards stay readable on mobile.

**Tech Stack:** Python FastAPI, Groq chat completions, Pydantic request validation, vanilla HTML/CSS/JS, and `unittest` regression tests.

---

### Task 1: Lock in the new authentic long-review API contract

**Files:**
- Modify: `main.py`
- Test: `tests/test_generation_model.py`

- [ ] **Step 1: Write failing tests for the `ready` and `needs_more_details` contracts**

```python
# in tests/test_generation_model.py
fake_client = SimpleNamespace(
    chat=SimpleNamespace(
        completions=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps({"status": "ready", "reviews": reviews})
                        )
                    )
                ]
            )
        )
    )
)
```

- [ ] **Step 2: Run the focused API tests to confirm they fail under the current implementation**

Run: `python -m unittest tests.test_generation_model -v`
Expected: FAIL with assertion mismatches around the old 50–60-word contract and missing `status` response field.

- [ ] **Step 3: Update the request/response models and prompt builder in `main.py`**

```python
class ReviewResponse(BaseModel):
    status: str
    reviews: list[str] = Field(default_factory=list)
    rating: int
    language: str
    message: str | None = None
```

```python
return f'''You are a real Indian customer who just visited "{req.business_name}", a {req.business_type} in {req.location}.

Customer's actual visit notes:
{req.experience}

Write exactly {req.count} different first-person review drafts in {lang} for a {req.rating}-star experience.
Each draft must contain 100-120 words (counted as whitespace-separated tokens), inclusive, and use 4-6 natural sentences.

Rules:
- Use only facts explicitly present in the customer's notes.
- If the notes are too sparse for a natural long review, return {"status":"needs_more_details","reviews":[]} instead of padding with invented details.
- Do not invent dishes, staff names, service events, amenities, prices, or other visit details.
- Respond ONLY with one JSON object: {"status":"ready","reviews":[...]}
'''
```

- [ ] **Step 4: Run the same focused tests to confirm the API contract is correct**

Run: `python -m unittest tests.test_generation_model -v`
Expected: `ready` tests pass, `needs_more_details` tests pass, and invalid 99/121-word drafts still fail with 502.

- [ ] **Step 5: Commit**

```bash
git add main.py tests/test_generation_model.py
git commit -m "feat: add authentic long review contract"
```

### Task 2: Keep the frontend flow honest and mobile-safe

**Files:**
- Modify: `index.html`

- [ ] **Step 1: Update the UI to handle `needs_more_details` as a prompt, not an error**

```javascript
if (data.status === "needs_more_details") {
  renderCards([]);
  showError(data.message || "Please add a few details about your visit, such as what you ordered, how it tasted, or what stood out about the service.");
  return;
}
```

- [ ] **Step 2: Preserve the longer-card viewport behavior and editor sizing**

```css
.review-card {
  min-width: min(270px, calc(100vw - 80px));
  max-width: min(270px, calc(100vw - 80px));
  line-height: 1.6;
}
.review-textarea {
  min-height: 180px;
  max-height: 50vh;
}
```

- [ ] **Step 3: Check that the selected draft editor remains editable and that no horizontal overflow occurs at 390px**

Run a browser check at `390x844` and confirm the draft cards remain scrollable, the textarea height caps at half the viewport, and the document does not overflow horizontally.

- [ ] **Step 4: Commit**

```bash
git add index.html
git commit -m "fix: handle sparse notes and improve mobile review editor"
```

### Task 3: Regression validation

**Files:**
- Test: `tests/test_generation_model.py`

- [ ] **Step 1: Validate the exact count, 100–120 word limits, sparse-note response, and token budget**

```python
self.assertEqual(captured["max_tokens"], 8192)
self.assertEqual(response.json()["status"], "needs_more_details")
```

- [ ] **Step 2: Run the targeted suite**

Run: `python -m unittest tests.test_generation_model -v`
Expected: PASS with all long-draft, sparse-note, and note-length validations green.

- [ ] **Step 3: Check the whole local repo for regressions with the narrowest relevant runner**

Run: `python -m unittest discover -s tests -v`
Expected: Existing review-generation tests remain green.

---

### Outcome

This plan produces a review flow that stays faithful to what the customer actually experienced, refuses to invent missing details, asks for more specific visit notes when needed, and keeps the final review draft readable and editable on small mobile screens.
