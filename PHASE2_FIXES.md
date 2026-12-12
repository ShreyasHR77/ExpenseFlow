# ExpenseFlow Phase 2 fixes

## Changes made in this pass
- Removed a stray `ssssssss` token after the Google account-link callback assignment. It caused a JavaScript runtime `ReferenceError` and prevented all subsequent event handlers (including forgot password, profile menu, theme toggle and reset-token handling) from being registered.
- Updated both login and application brand marks to a visible stylized `E` rather than relying on the wallet icon glyph.
- Added full-width footer sizing and layout safeguards.
- Added explicit hidden-state styling for profile modal/dropdown and Google sign-in sections.
- Bumped frontend asset query versions to avoid stale browser cache.

## Verification
- `node --check frontend/script.js` passed.
- `python -m compileall -q backend` passed.

## Not yet verified
- Google OAuth in a real browser (requires the user's configured Google Client ID and allowed origin).
- Email password reset delivery (requires valid SMTP configuration).
- Live MySQL feature/API tests and full browser interaction tests.
- Dark theme visual coverage across every component.

Do not run database reset scripts. Keep the user's existing `.env` separately; it is intentionally excluded from this package.
