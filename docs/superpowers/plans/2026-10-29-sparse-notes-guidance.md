# Sparse Visit Notes Guidance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show sparse-note guidance as helpful information rather than an application error while preserving the existing authentic review-generation contract.

**Architecture:** Keep the backend response and review rules unchanged. In `index.html`, give `needs_more_details` its own accessible informational notice, preserve the current note and selected rating, and reserve the existing error element for actual request or generation failures.

**Tech Stack:** Vanilla HTML, CSS, JavaScript, FastAPI response contract, VS Code integrated browser, Python `unittest`.

---

### File responsibilities

- `index.html`: owns customer-visible guidance, review-generation response handling, and hide/show state for draft and platform controls.
- `main.py`: unchanged; continues returning `needs_more_details` with HTTP 200 for insufficient first-hand detail.
- `tests/test_generation_model.py`: unchanged; backend tests already cover `needs_more_details` and successful generation.

### Task 1: Add a separate accessible information notice

**Files:**
- Modify: `index.html`

- [ ] **Step 1: Reproduce the current browser behavior before editing**

Open `http://127.0.0.1:5500/index.html`. Enter `good service` and choose 4 stars. Confirm the request returns HTTP 200 with `status: "needs_more_details"` and the message appears in the orange `#errorMsg` element. This confirms the symptom is presentation, not a backend failure.

- [ ] **Step 2: Add a failing browser assertion for the desired notice**

With the page open, use the browser Playwright runner to intercept the generation request:

```javascript
await page.route("**/generate-reviews", route => route.fulfill({
  status: 200,
  contentType: "application/json",
  body: JSON.stringify({
    status: "needs_more_details",
    reviews: [],
    rating: 4,
    language: "english",
    message: "Add details about your visit."
  })
}));
await page.reload();
await page.locator("#experienceText").fill("good service");
await page.locator('[data-val="4"]').click();
return {
  infoVisible: await page.locator("#detailsMsg").isVisible(),
  errorVisible: await page.locator("#errorMsg").isVisible()
};
```

Expected before implementation: `infoVisible` is false and the message is shown via the error element.

- [ ] **Step 3: Add the informational notice markup and styles**

Add a hidden element near `#errorMsg`:

```html
<div class="details-msg hidden" id="detailsMsg" role="status" aria-live="polite"></div>
```

Add a calm, readable style that distinguishes it from `.error-msg`:

```css
.details-msg {
  width: 100%;
  padding: 12px 14px;
  border: 1px solid #DCD3FF;
  border-radius: 12px;
  background: #FCFAFF;
  color: #51418A;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.55;
  text-align: center;
  margin-bottom: 12px;
}
```

- [ ] **Step 4: Run the browser assertion again**

Repeat the intercepted `needs_more_details` scenario. Expected: `infoVisible` is true and `errorVisible` is false.

### Task 2: Keep status and error handling separate

**Files:**
- Modify: `index.html`

- [ ] **Step 1: Clear stale messages when a generation attempt begins**

In `generateReviews()`, hide both `#errorMsg` and `#detailsMsg` before showing the loading state.

- [ ] **Step 2: Show actionable details guidance without clearing user state**

In the `data.status === "needs_more_details"` branch, hide loading, drafts, editor, submit button, and platform sheet; set the information notice text; show `#detailsMsg`; and return. Use this exact message fallback:

```javascript
data.message || "To write an authentic review, add one or two specifics above—for example, what the staff did that felt good or how it affected your visit. Then tap your star rating again to try."
```

Do not clear `experienceText` or `rating`.

- [ ] **Step 3: Keep actual request failures in the error element**

In the `catch` branch, hide `#detailsMsg` before calling `showError(...)`. This ensures HTTP errors, network failures, and malformed responses still look like errors.

- [ ] **Step 4: Verify the sparse-note state in the browser**

With the mocked response, confirm that:
- the info notice is visible, has `role="status"`, and contains retry instructions;
- `#experienceText` still contains `good service`;
- the four-star rating remains active;
- `#cardsWrap`, `#textareaWrap`, and `#platformSheet` remain hidden.

- [ ] **Step 5: Verify the other response states**

Mock a valid `ready` response with one 100-word review and confirm the draft card appears with no details notice or error. Mock an HTTP 502 response and confirm `#errorMsg` appears while `#detailsMsg` stays hidden.

### Task 3: Run regression checks and review the diff

**Files:**
- Test: `tests/test_generation_model.py`

- [ ] **Step 1: Run the backend review-generation regression tests**

Run: `python -m unittest tests.test_generation_model -v`

Expected: all tests pass, including the sparse-notes HTTP 200 response and valid long-review generation.

- [ ] **Step 2: Inspect the final diff**

Run: `git diff --check; git diff -- index.html`

Expected: no whitespace errors; only the sparse-note message presentation and related state handling change in `index.html`.

---

### Self-review

- Spec coverage: separate accessible info state, clear retry instruction, preserved notes/rating, hidden draft/platform controls, unchanged error presentation, and backend regression validation are covered above.
- Placeholder scan: no TBD/TODO instructions; all proposed copy, selectors, and expected browser outcomes are specified.
- Contract consistency: API fields remain `status`, `reviews`, `rating`, `language`, and optional `message`; the browser checks target existing DOM IDs plus the new `detailsMsg`.
