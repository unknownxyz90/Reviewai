# Longer Review Drafts for Mobile

## Goal

Generate useful, grounded review drafts of 50–60 words and make them comfortable to read and edit on a mobile screen.

## Customer flow and requirements

- Keep the existing experience → rating → 30 drafts → draft selection → one platform → Copy & Submit flow.
- Ask for up to 1,000 characters of customer visit notes, matching the browser input limit and FastAPI request validation.
- Generate 30 rating-appropriate drafts, each containing 50–60 words.
- Count words as whitespace-separated tokens; punctuation stays attached to its token, so a hyphenated term without spaces counts as one word.
- Continue using only facts and experience details supplied in the customer's notes. Longer copy must not invent menu items, staff names, service events, amenities, prices, or other visit details.
- Validate each generated draft's word count on the backend. If a response contains a draft outside the 50–60 word range, return the existing customer-safe generation failure instead of truncating or presenting nonconforming output as valid.
- Make longer draft cards and the editable review field fit mobile screens, remain readable, and avoid horizontal page overflow.
- Keep the current rating sentiment, language selection, platform destinations, and selection/submit behavior unchanged.

## Implementation boundaries

- Update `main.py` request validation and generation prompt/output validation.
- Update `index.html` input limit, mobile draft-card sizing, and expandable review editor behavior.
- Update `tests/test_generation_model.py` to cover 50- and 60-word acceptance, out-of-range rejection, and the 1,000-character input boundary.
- No dependency or database changes.

## Error behavior

Invalid or incomplete model output remains an explicit generation failure. Do not silently truncate drafts or claim a nonconforming response succeeded. Existing frontend error handling displays the failure so the customer can retry.

## Validation

- API tests confirm notes up to 1,000 characters are accepted and longer notes are rejected.
- API tests confirm exactly 30 valid 50–60 word drafts are returned and drafts below or above the range are rejected.
- Browser checks confirm longer drafts can be read and edited at a 390px mobile viewport without horizontal page overflow.
- Existing API regression tests remain passing.
