# Long Reviews from Short Notes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate 30–40 review drafts of 100–150 words from any non-empty customer note and selected rating, without inventing specific visit details.

**Architecture:** Add an accessible count selector to the existing single-page UI and send its value to the FastAPI endpoint. The backend accepts counts from 30 through 40, asks Groq for exactly that many 100–150-word drafts, validates each returned draft, and no longer rejects sparse notes solely for lacking detail. Increase the default output-token budget so the largest response can fit, while retaining the existing environment override.

**Tech Stack:** FastAPI, Pydantic, Groq Async client, vanilla HTML/CSS/JavaScript, Python `unittest`, Docker Compose.

---

### File responsibilities

- `index.html`: accessible 30–40 draft selector (default 30), request count, existing generation flow and draft display.
- `main.py`: API count bounds, prompt rules, model output parsing and 100–150-word validation, default Groq output-token budget.
- `tests/test_generation_model.py`: mocked API tests for sparse notes, count and word boundaries, malformed results, and prompt contents.
- `docker-compose.yml`: container default for the larger completion budget; preserve `MAX_TOKENS` environment override.
- `README.md`: document the new count/length behavior and matching token-budget setting.

### Task 1: Lock the API contract with tests

**Files:**
- Modify: `tests/test_generation_model.py`
- Modify: `main.py`

- [ ] **Step 1: Add a review fixture helper and update existing valid fixtures**

Add this helper inside `ReviewGenerationModelTests`:

```python
    @staticmethod
    def make_reviews(count: int, word_count: int = 100) -> list[str]:
        return [
            " ".join(f"review{review}word{word}" for word in range(word_count))
            for review in range(count)
        ]
```

Update every otherwise-valid request in the existing tests to use a count from 30 through 40; do not leave old test requests with counts 1, 2, or 3. Use 30 returned drafts for count 30 and 40 returned drafts for count 40. Update prompt assertions from `100-120 words` to `100-150 words`. Replace the hard-coded completion-budget assertion with `self.assertEqual(captured["max_tokens"], main.MAX_TOKENS)` so an explicit environment override remains supported.

- [ ] **Step 2: Add failing tests for sparse notes, count limits, and word limits**

Add tests that post `"staff and food"` with rating 4 and count 30, mock a ready response, and assert HTTP 200 with 30 returned drafts. Assert the captured user prompt contains the note, requests exactly 30 drafts of 100–150 words, and instructs the model not to invent specific visit details.

Add count-boundary coverage for 30 and 40 accepted and 29 and 41 rejected with HTTP 422 before the model is called. Add word-boundary coverage for 100 and 150 accepted and 99 and 151 rejected with HTTP 502. Use the existing `TestClient` and mocked Groq client patterns; every valid mocked response must contain exactly the request's count.

- [ ] **Step 3: Run the focused tests and confirm they fail**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_generation_model -v
```

Expected: failures show the current API incorrectly accepts count 29, rejects count 40, still prompts for 100–120 words, returns `needs_more_details` for sparse notes, and rejects valid 150-word responses.

- [ ] **Step 4: Update the backend request bounds, prompt, and validation**

In `ReviewRequest`, set the count field to:

```python
count: int = Field(default=30, ge=30, le=40)
```

In `build_prompt`, request exactly `req.count` drafts, each 100–150 whitespace-separated words. Remove the `needs_more_details` alternative for sparse notes. Instruct the model to use note keywords and rating for broad sentiment, avoid specific unsupported visit claims, and allow generic or similar wording when notes are short.

In `generate_reviews`, stop returning `needs_more_details` for sparse notes; treat it as nonconforming model output rather than a successful customer response. Validate the exact requested review count and enforce:

```python
if any(not 100 <= len(item.split()) <= 150 for item in reviews):
    raise ValueError("Model returned an invalid review list")
```

Set the default `MAX_TOKENS` to 16384 while continuing to honor an explicitly configured environment value.

- [ ] **Step 5: Rerun the focused backend tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_generation_model -v
```

Expected: all tests pass, including sparse-note generation, 30/40 count boundaries, and 100/150 word boundaries; 29/41 counts, 99/151 words, incomplete lists, and malformed output fail explicitly.

### Task 2: Add the draft-count control to the UI

**Files:**
- Modify: `index.html`

- [ ] **Step 1: Add an accessible count selector before the star buttons**

Add a labeled control between the experience notes and stars, with `id="draftCountInput"`, a default value of 30, and options for every integer from 30 through 40. Reuse the existing experience field font, border, radius, and focus styling so the selector fits the mobile layout. Use a visible label such as “Number of review drafts”.

- [ ] **Step 2: Send the selected count to the backend**

Capture the selector once near the existing `experienceText` reference:

```javascript
const draftCountInput = document.getElementById("draftCountInput");
```

Replace the fixed request field:

```javascript
count: 30,
```

with:

```javascript
count: Number(draftCountInput.value),
```

Leave star selection, in-flight guarding, draft rendering, and submission behavior unchanged.

- [ ] **Step 3: Check selector defaults and request payload in the browser**

Open the app and intercept `POST /generate-reviews`. Verify the selector initially reads `30`, select `40`, enter `staff and food`, and click the 4-star button. Confirm the request body contains `count: 40`, the note, and rating 4. Fulfill the request with 40 mocked drafts and confirm `#draftCount` displays `40 drafts` and the existing draft cards render.

### Task 3: Keep runtime configuration and documentation aligned

**Files:**
- Modify: `docker-compose.yml`
- Modify: `README.md`

- [ ] **Step 1: Raise the Compose default completion budget**

Change only the default in the existing environment mapping:

```yaml
- MAX_TOKENS=${MAX_TOKENS:-16384}
```

Keep the `MAX_TOKENS` override intact; do not edit the local `.env` file.

- [ ] **Step 2: Update the README behavior and configuration**

Update the feature description and API endpoint description to state 30–40 drafts, default 30, each 100–150 words, with short non-empty notes accepted. Update the documented `MAX_TOKENS` example from 8192 to 16384. Keep setup instructions, API key guidance, and unrelated documentation unchanged.

- [ ] **Step 3: Check for stale review limits in the touched files**

Run:

```powershell
rg -n "100-120|8192|30 review drafts|count: 30" main.py index.html tests\test_generation_model.py docker-compose.yml README.md
```

Expected: the old `100-120` and runtime/default `8192` references are gone from the touched configuration and documentation. A `count: 30` occurrence is acceptable in a test that verifies the default or the lower valid boundary; the UI request itself must use the selector value.

### Task 4: Run regression validation

**Files:**
- Test: `tests/test_generation_model.py`
- Verify: `index.html`

- [ ] **Step 1: Run the entire existing test suite**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: all tests pass without calling the live Groq API.

- [ ] **Step 2: Verify the browser flow at both count boundaries**

Use the browser with a mocked `POST /generate-reviews` response. Confirm count 30 and count 40 can each be selected and sent; the matching number of cards renders; the selected review remains editable; and the platform and submit controls still work as before. Confirm the page has no horizontal overflow at a 390px mobile viewport.

- [ ] **Step 3: Inspect the final diff**

Run:

```powershell
git diff --check
git status --short
git diff -- main.py index.html tests\test_generation_model.py docker-compose.yml README.md
```

Expected: no whitespace errors; only the approved count selector, review-generation contract, output-budget configuration, directly related tests, and documentation are changed. Do not stage or revert pre-existing workspace changes.

---

### Self-review

- Spec coverage: sparse non-empty notes, rating use, no invented specific visit claims, 30–40 count selection with default 30, 100–150 whitespace-word validation, explicit API/model errors, and unchanged draft submission flow are covered.
- Placeholder scan: the plan contains no TODO/TBD instructions; test inputs, commands, selectors, and expected outcomes are specified.
- Contract consistency: the UI sends `count` from `draftCountInput`; `ReviewRequest` accepts 30–40 with default 30; the prompt uses `req.count`; tests provide exactly that many drafts; response validation enforces 100–150 words.
