# Long Review Drafts from Short Notes

## Goal

Generate a set of long review drafts from a customer's short note or keywords and selected star rating, without requiring the customer to add more details.

## Current behavior

The frontend requests 30 drafts. The backend asks for 100–120 words per draft and can return `needs_more_details` when the note is too sparse to support long, grounded reviews. The desired behavior is to generate drafts from short notes such as “staff and food” plus the selected rating.

## Approved design

- Accept any non-empty note with a valid rating as sufficient to start generation. Do not return `needs_more_details` solely because the note is short.
- Add a draft-count control allowing 30–40 drafts per request, defaulting to 30.
- Generate each draft in the 100–150 whitespace-separated word range.
- Use the note's keywords and selected rating to guide broad descriptions and sentiment. Do not invent specific dishes, staff actions, service events, amenities, prices, or other visit facts absent from the note.
- Sparse notes may produce generic and similar-sounding drafts; avoid adding unsupported details merely to make options sound different.
- Keep genuine API, network, malformed-output, and nonconforming-output failures explicit.
- Preserve the existing review-selection and submission flow.

## Scope

- Update `index.html` to let the customer choose 30–40 drafts, default 30.
- Update `main.py` request validation, prompt, and output validation for 30–40 drafts of 100–150 words.
- Update focused backend tests for sparse notes, count boundaries, word-count boundaries, and invalid model output.
- Do not change dependencies, business details, rate limits, language behavior, or platform destinations.

## Acceptance criteria

1. Any non-empty note plus a valid rating proceeds to generation, even when the note contains only a few keywords.
2. The count control defaults to 30 and permits values through 40; requests below 30 or above 40 are rejected.
3. A successful response contains exactly the requested number of non-empty drafts, each containing 100–150 whitespace-separated words.
4. Drafts may be general or repetitive for sparse notes, but do not claim specific visit details not supplied by the customer.
5. Genuine API failures and malformed or nonconforming model output remain explicit errors.
6. Existing draft selection, platform selection, and submission behavior is unchanged.
