# Longer Mobile Review Drafts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate 30 customer-note-grounded review drafts of exactly 50–60 whitespace-separated words and make them readable and editable on mobile.

**Architecture:** Keep the existing FastAPI generation endpoint and single-page frontend. Increase the experience-note limit consistently to 1,000 characters, instruct the model to generate 50–60-word drafts, and validate every draft server-side before returning success. Adjust only the review-card and editor presentation needed for longer text.

**Tech Stack:** Python, FastAPI, Pydantic v2, unittest/TestClient, HTML, CSS, browser JavaScript, mobile viewport validation.

---

## Files and responsibilities

- Modify `main.py`: accept notes up to 1,000 characters, request 50–60-word drafts, and reject any response whose draft count or word count is invalid.
- Modify `tests/test_generation_model.py`: cover the new prompt, exact word-count boundaries, invalid generated lengths, and note-length boundaries.
- Modify `index.html`: raise the experience textarea limit to 1,000 and present long drafts/editable text comfortably on mobile.
- Do not change the existing 30-draft count, rating guidance, language behavior, selected-platform flow, API response shape, or platform URLs.
- Preserve pre-existing local modifications in `main.py` and `index.html`; do not remove or stage unrelated edits.

## Word-count contract

Count a draft with Python's `len(review.split())`: whitespace-separated tokens count as words; punctuation remains attached, and a hyphenated term without whitespace counts as one token. Every returned draft must contain at least 50 and at most 60 tokens, inclusive.

### Task 1: Test the API word-count and note-length contract

**Files:**
- Modify: `tests/test_generation_model.py`
- Verify against: `main.py`

- [ ] **Step 1: Update the successful 30-review fixture**

In `test_generates_thirty_reviews_using_only_customer_notes`, replace the short `Draft {index}` fixture with 30 valid 50-word strings:

```python
reviews = [
    " ".join(f"review{index}word{word}" for word in range(50))
    for index in range(30)
]
```

Add `self.assertIn("50-60 words", user_prompt)` while retaining the assertions for all 30 reviews, customer-note grounding, model name, and token limit.

- [ ] **Step 2: Add API tests for inclusive word-count boundaries**

Add a test with a mocked model response containing two review strings, one exactly 50 tokens and one exactly 60 tokens. Send `count: 2` to `/generate-reviews` and assert HTTP 200 and both reviews returned unchanged:

```python
valid_reviews = [
    " ".join(f"fifty{word}" for word in range(50)),
    " ".join(f"sixty{word}" for word in range(60)),
]
```

- [ ] **Step 3: Add API tests for out-of-range model drafts**

Add a test that sends a complete response list but includes a 49-token draft, then a 61-token draft, in separate requests. Mock the model to return `count: 2` drafts each time and assert each request returns HTTP 502 with:

```text
Review generation failed. Please try again.
```

Use different content for each token, such as `" ".join(f"word{i}" for i in range(word_count))`, so token counting is unambiguous.

- [ ] **Step 4: Add 1,000-character note boundary tests**

Add a test using a valid mocked 50-token response and send one request with `experience` equal to `"x" * 1000` and another with `"x" * 1001`. Assert the first succeeds, the second returns 422, and the model is called only for the accepted request.

- [ ] **Step 5: Run the focused tests and confirm the new cases fail**

From the project root, run:

```powershell
& "C:\Users\Chetan Prajapat\AppData\Local\Python\pythoncore-3.12-64\python.exe" -m unittest discover -s tests -p "test_generation_model.py" -v
```

Expected before the implementation: existing unrelated tests may pass, but new 50–60-word prompt, boundary, and 1,000-character note tests fail.

### Task 2: Implement the backend contract

**Files:**
- Modify: `main.py`
- Test: `tests/test_generation_model.py`

- [ ] **Step 1: Raise the experience limit**

Change only `ReviewRequest.experience`'s `max_length` from `500` to `1000`; keep `min_length=1` and the existing whitespace-only validator.

- [ ] **Step 2: Request 50–60 words per draft**

In `build_prompt`, replace the existing short-review sentence and one-to-two-sentence rule with:

```text
Write exactly {req.count} different first-person review drafts in {lang} for a {req.rating}-star experience.
Each draft must contain 50–60 whitespace-separated words, inclusive, and use 2–4 natural sentences.
```

Add explicit rules that the word count is based on whitespace-separated tokens, each draft must remain in the requested range, and a draft must not be padded with repeated phrases. Retain all existing customer-note-only, no-invented-details, rating-tone, and JSON-only requirements.

- [ ] **Step 3: Reject nonconforming generated lengths**

Extend the existing post-parse model-output validation. Keep the existing list type, exact requested count, string type, and non-empty string checks. Also reject if any review has a whitespace-split token count outside the inclusive range:

```python
any(not 50 <= len(item.split()) <= 60 for item in reviews)
```

Do not trim, truncate, pad, or otherwise alter drafts to force a match. Preserve the current logged, customer-safe HTTP 502 behavior.

- [ ] **Step 4: Run the focused API tests**

Run:

```powershell
& "C:\Users\Chetan Prajapat\AppData\Local\Python\pythoncore-3.12-64\python.exe" -m unittest discover -s tests -p "test_generation_model.py" -v
```

Expected: all existing and new API tests pass. In particular, 50 and 60 tokens succeed, 49 and 61 tokens return 502, and 1,000 versus 1,001 note characters produce 200 versus 422.

### Task 3: Fit the longer drafts in the mobile UI

**Files:**
- Modify: `index.html`
- Validate: Browser at 390×844

- [ ] **Step 1: Raise the browser note limit**

Change the experience textarea from `maxlength="500"` to `maxlength="1000"` so it matches the API limit.

- [ ] **Step 2: Increase mobile review-card space**

Inside the existing `@media (max-width: 480px)` block, override `.review-card` so its width is `min(270px, calc(100vw - 80px))`, its `min-width` and `max-width` use the same value, and its `min-height` is `180px`. Preserve the horizontal swipe row and existing readable 14px mobile text.

- [ ] **Step 3: Make the review editor expand to its text**

Set `.review-textarea` to a 150px minimum height with a bounded maximum height of `50vh` and vertical scrolling when the text exceeds the maximum. Add a small `resizeReviewEditor()` helper that resets the textarea height to `auto`, then sets its height to the smaller of its `scrollHeight` and half the viewport height. Call it after loading a draft and on `reviewText` input; retain the existing platform-state input listener.

- [ ] **Step 4: Verify the long-draft mobile layout**

Open the updated page at 390×844 with a stubbed generation response containing representative 50–60-word reviews. Verify the card text is readable and swipeable, selecting a card loads the full text into an editor that expands (and scrolls if capped), typing remains possible, and `document.documentElement.scrollWidth <= window.innerWidth`.

- [ ] **Step 5: Run the focused API suite and inspect the diff**

Run the focused unittest command from Task 2, then run:

```powershell
git diff --check
git status --short
```

Expected: tests pass; no whitespace errors; changes are limited to the implementation files and this plan. Leave any pre-existing local modifications unstaged and unaltered.
