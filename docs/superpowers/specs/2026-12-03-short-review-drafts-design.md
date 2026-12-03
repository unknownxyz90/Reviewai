# Short Review Drafts from Sparse Notes

## Goal

Let a customer generate review drafts after entering a short keyword or phrase and choosing a star rating, without requiring extra visit details.

## Current behavior

The frontend sends a non-empty note and the selected rating to the backend. The backend asks the model for 30 first-person drafts of 100–120 words each, and permits `needs_more_details` when the note cannot support that length. This is why a short note such as “staff are good” does not produce drafts.

## Approved design

- Generate concise drafts of 1–3 sentences from any non-empty customer note and a valid rating.
- Preserve the existing 30-draft count, star-selection flow, language, and remaining review-selection/submission UI.
- Use the rating to guide sentiment, but do not add visit facts that the customer did not provide. Do not invent menu items, staff actions, service events, or other specifics.
- Do not return `needs_more_details` merely because the note is brief. Sparse notes can result in similar drafts; variation must not come at the cost of fabricated details.
- Continue surfacing genuine API, network, and invalid-model-output failures through the existing error flow.

## Scope

- Update the generation prompt and output validation in `main.py` for concise drafts.
- Keep the frontend interaction intact; a non-empty note plus a selected star rating should proceed directly to generation.
- Update focused backend tests for short notes, concise output, rating and note grounding, and malformed or invalid-length model output.
- Do not change dependencies, business details, rate limits, review count, or platform behavior.

## Acceptance criteria

1. A non-empty short note and a valid rating are sufficient to request drafts; insufficient detail alone does not produce `needs_more_details`.
2. A successful response contains exactly the requested number of non-empty drafts, each containing 1–3 sentences.
3. Drafts use the supplied note and selected rating without inventing specific visit details.
4. Blank notes, invalid ratings, genuine API failures, and malformed or nonconforming model output remain explicit errors.
5. Existing review selection and submission behavior is unchanged.
