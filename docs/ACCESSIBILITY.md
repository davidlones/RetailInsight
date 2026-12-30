# Accessibility and mobile review

The main task is answering a workplace question while someone may have only one hand free. The small-screen interface keeps the next action, phone link and editable text near the answer. More technical detail lives in the optional evidence disclosure. A separate reply field keeps the worker from retyping the original situation.

## Features and checks

| Area | Implementation | How to review |
| --- | --- | --- |
| Keyboard | Native inputs, buttons and disclosure controls. Skip link, Escape for the menu and Ctrl/Command + Enter in the composer. | Navigate by Tab and Shift+Tab. Submit a question, follow the focus to the answer and reach the reply and source controls. |
| Screen readers | Form labels, main landmark, named navigation, current page indication, status messages and a focusable response heading. | Check reading order and link text with VoiceOver and TalkBack. Confirm the inspector announces open and closed states. |
| Display | System, light and dark themes. Large text preference, responsive layout and device safe-area spacing. | Try 320–390 CSS pixels, tablet and desktop widths. Increase system text and zoom to 200%. Check wrapping, scrolling, source identifiers and keyboard obstruction. |
| Touch | Large controls, explicit actions and manual barcode input. Camera recognition depends on support and permission. | Confirm the attendance link opens the dialer without placing a call. Decline camera access and use typed search. |
| Sensitive content | Automatic journal locking, no automatic submission, editable drafts, explicit replacement of edited text and session recovery. | Use fictional details, switch applications, return, unlock, compare revised wording and clear the conversation. |
| Motion and bandwidth | Reduced-motion rules, system fonts, local icon and small text-based assets. Missing inference has a visible fallback. | Turn on reduced motion. Run without a model and inspect the service status. Interrupt login and try again. |

Automated Chromium and WebKit runs cover phone-width viewports. The desktop and tablet checks exercise layout with dark mode and large type. An automated accessibility scan is only a starting point. Native screen-reader behavior, real hardware, magnification, switch controls, speech input and users’ experiences of stressful situations still require human evaluation. No accessibility certification is claimed.

## Contrast spot checks

After automated review left color contrast open, we checked the declared sRGB color pairs. In the light theme, main text on the page measured 13.05 to 1 and secondary text on cards 5.97 to 1. In the dark theme these measured 15.26 and 9.09 to 1. The white primary button text measured 8.27 and 6.82 to 1 respectively. The previous light focus outline measured 2.97 to 1 against cards. The release uses the theme accent instead, measuring 8.20 to 1 on light cards and 9.13 to 1 on dark cards. Input outlines and placeholders use the secondary color. These spot checks cannot establish the contrast of every state, operating-system control or custom theme.

## Research review

The version 2.1.0 browser checks exercised the Research controls at 390 pixels in Chromium and WebKit, link previews, follow-up, result download, draft return and layout bounds. Labels identify evidence type without relying on color. Test keyboard navigation, large text, focus after result updates, VoiceOver and TalkBack with the intended users before making a conformance claim. The earlier automated sample did not cover every new view.

In 2.1.1, the community search uses a native disclosure, a labeled provider and destination, a separate editable public query, a send button and a live status region. Editing the local query clears the review. Provider health, timing, publication dates and coverage are text. Links wrap on narrow screens. Verify keyboard, VoiceOver and TalkBack behavior on physical devices before claiming accessibility conformance.
