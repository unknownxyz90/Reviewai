# Platform-First Review Submission

## Goal

Make review submission clearer by asking the customer to select one destination before they copy and submit their review.

## Customer flow

1. The customer enters visit notes, chooses a star rating, and generates review drafts.
2. The customer selects a draft. Only then does the platform panel appear.
3. The customer selects Google, Justdial, or Instagram. The selected platform is highlighted and the other platforms are disabled for this review.
4. A `Copy & Submit` button below the platform options becomes available. Activating it copies the current editable review text and opens the selected platform.
5. Starting another review clears the selected draft, platform lock, note, and rating.

The customer can edit the review text before activating `Copy & Submit`. Choosing another review draft does not silently unlock or change a selected platform; the customer uses the new-review action to reset the flow.

## Implementation

Keep the flow in the existing single-page `index.html`; no backend or API changes are needed. Move the platform-selection step ahead of the copy action, show the platform panel after a review draft is selected, and place the submit button beneath the platform controls. Prevent platform navigation if copying fails and show a visible error. Retain the current configured Google, Justdial, and Instagram URLs.

## Validation

- Before a draft is selected, platform options remain hidden.
- After selecting a draft, the three configured platform options appear, while `Copy & Submit` stays unavailable until a platform is chosen.
- Selecting one platform immediately locks the other two.
- `Copy & Submit` copies the current text and opens only the chosen destination.
- Clipboard failure is visible and does not open a platform.
- Starting another review clears selection and unlocks all platform choices.
- Existing review generation behavior remains unchanged.
