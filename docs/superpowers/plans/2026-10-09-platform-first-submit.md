# Platform-First Review Submission Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a customer select a review draft, choose exactly one platform, then copy and open that selected platform with one clearly ordered action.

**Architecture:** Keep the existing review workflow and platform configuration in `index.html`. Track whether a draft has been selected and whether a platform has been locked; show the platform panel only after draft selection, and move the submit button below the platform choices. On submit, copy the current edited review text and navigate only to the selected platform; surface clipboard or popup failures.

**Tech Stack:** HTML, CSS, browser JavaScript, VS Code browser/Playwright validation, Python `unittest` regression tests.

---

## Files and responsibilities

- Modify `index.html`: order the review, platform, and submit steps; track draft/platform selection; lock destinations; copy and open the selected destination; reset the state.
- Do not change `main.py`, the generation endpoint, platform URLs, or backend request/response format.
- The design is documented in `docs/superpowers/specs/2026-10-09-platform-first-submit-design.md`.

### Task 1: Reorder the customer submission flow

**Files:**
- Modify: `index.html`
- Validate: Browser interaction using a stubbed `/generate-reviews` response; backend regression tests in `tests/test_generation_model.py`

- [x] **Step 1: Reproduce the desired behavior before editing**

Opened the current page with a stubbed generation response. Before selecting a draft the platform panel was hidden but the submit button was already enabled; selecting a draft did not reveal the platform panel. This reproduced the flow mismatch.

- [x] **Step 2: Update the HTML order**

Moved the existing `Copy & Submit` button into `.platform-sheet`, after `#platformGrid` and before `#newReviewBtn`. The panel remains hidden until the customer selects a draft.

- [x] **Step 3: Track draft selection and show the platform panel**

Added `hasSelectedDraft` state. Selecting a draft fills the editable field, shows the platform panel, and keeps submit disabled until a platform is selected. Selecting a new rating starts a fresh generation and clears the previous draft/platform state. A draft can still be changed without unlocking an already selected platform.

- [x] **Step 4: Make platform selection lock destinations without submitting**

Selecting a platform highlights it, disables the other choices, and enables submit only when a selected draft and non-empty text exist. Platform selection itself neither copies text nor opens a URL.

- [x] **Step 5: Copy and open only on `Copy & Submit`**

The submit click opens a blank tab synchronously, copies the current edited text, and navigates that tab only after copy succeeds. Clipboard, navigation, and popup-blocking failures show visible errors; copy failure closes the blank tab and prevents destination navigation. Submission-in-progress disables other flow actions to prevent state races.

- [x] **Step 6: Reset the complete flow**

`Start another review` clears the note, rating, review text, selected draft, and platform lock, and restores the choices for a new flow.

- [x] **Step 7: Verify the browser flow and failure handling**

At a 390×844 viewport, browser checks verified: the platform panel remains hidden before draft selection; it appears after draft selection; submit stays disabled until a platform is chosen; a chosen platform disables the other two; edited text is copied and only the selected Google/Justdial/Instagram destination is requested; a new rating clears platform state; clipboard failure shows an error without navigation; popup blocking shows an error and clears stale success feedback; and the document has no horizontal overflow. A held clipboard promise verified other flow actions remain disabled while submitting. Clipboard fallback was also verified.

- [x] **Step 8: Run backend regression tests**

Run from the project root:

```powershell
& "C:\Users\Chetan Prajapat\AppData\Local\Python\pythoncore-3.12-64\python.exe" -m unittest discover -s tests -p "test_generation_model.py" -v
```

Expected: all existing review-generation tests pass; no API contract changes are required.

- [x] **Step 9: Review the final diff**

Run:

```powershell
git diff --check
git status --short
```

Expected: no whitespace errors and only the intended `index.html` implementation change plus this completed plan document.
