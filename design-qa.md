# Design QA — CapyVoice / Granola-inspired redesign

Date: 2026-08-03

## Visual target

- Editorial desktop interface with a warm neutral palette and olive accents.
- Preview viewport: desktop, 720 px high.

## Review

| Area | Result | Notes |
| --- | --- | --- |
| Shell and hierarchy | Pass | Calm off-white shell, persistent sidebar, restrained chrome and document-led content match the reference architecture. |
| Typography | Pass | Editorial serif headings/content and neutral system UI type reproduce the reference's editorial/product split without external font dependencies. |
| Spacing and density | Pass | Content width, breathing room, list rhythm and persistent bottom action bar follow the source proportions. |
| Color and surfaces | Pass | Neutral warm background, white active surfaces and olive accent match the visual target while retaining CapyVoice recording red. |
| Components and states | Pass | Navigation, history list, search, API form, theme selection, empty state, recording/transcribing states and local-model onboarding are coherent. |
| Accessibility | Pass | Navigation and theme choices use semantic buttons; focus states are visible; form controls have labels; contrast is legible in light and dark themes. |
| Responsiveness | Pass | Sidebar compacts below 680 px, content/footer reposition, and the app enforces a practical desktop minimum size. |
| Functional fidelity | Pass | Search, navigation, copy action and theme switching were exercised in the rendered preview. |

## Issues found and resolved

- P1: remote web fonts conflicted with offline behavior — replaced with local system font stacks.
- P1: the configured theme did not affect the HTML interface — added light/dark/auto theme application.
- P1: transcription text was embedded into inline JavaScript — replaced with indexed event listeners and escaped output.
- P1: global recording state was not reflected in the main window — synchronized Python state with the contextual bar.
- P2: navigation and theme cards were non-semantic clickable `div` elements — converted to keyboard-accessible buttons.
- P2: the default Ctrl+Space shortcut was missing from settings — added and synchronized across the interface.
- P2: history had no findability control — added working local search with an explicit zero-results state.
- P2: the “none” overlay style still created a full overlay — made it truly disabled.
- P2: the API disclosure used emoji/glyph controls and obsolete plan copy — replaced with text controls and provider-neutral copy.
- P2: legacy card-heavy history and dot-grid visual noise diverged from the reference — replaced with an editorial timeline and clean shell.

Final result: passed
