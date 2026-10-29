# Clear Guidance for Sparse Visit Notes

## Goal

Make the successful `needs_more_details` response understandable as guidance rather than a generation error, while preserving the authenticity rule that review drafts must be grounded in the customer's own visit notes.

## Current behavior

The backend returns HTTP 200 with `status: "needs_more_details"` when notes are too sparse for natural long reviews. The frontend currently displays the response using the same orange error element used for failed requests. For example, notes containing only “good service” are insufficient to support a 100–120-word first-person review without adding unverified details.

## Design

- Keep the API contract and sparse-note decision unchanged.
- Render `needs_more_details` as a non-error informational notice with accessible status semantics and calm styling.
- Explain what kind of detail to add, using the existing note and selected rating without clearing either.
- Tell the customer to add one or two specifics (for example, what the staff did that felt good or how it affected the visit) and tap the chosen star rating again to retry.
- Hide draft, editor, platform, and submit controls while additional detail is needed.
- Keep true HTTP, network, malformed-response, and generation failures in the existing error presentation.

## Scope

- Update only the customer guidance markup, styling, and frontend response handling in `index.html`.
- Add focused validation for the sparse-note UI path, then verify both the sparse-note and successful-draft flows in a browser.
- Do not change backend generation, review length, API response shape, platform behavior, or note limits.

## Acceptance criteria

1. A `needs_more_details` response shows a calm informational prompt, not an error.
2. The prompt tells the customer what details to add and how to retry.
3. Existing notes and selected rating remain available; review/platform controls remain hidden.
4. A successful response still shows selectable drafts.
5. A genuine request failure still uses the existing error message behavior.
6. Backend review-generation regression tests pass.
