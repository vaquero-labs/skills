---
name: immediate-intent
description: Design, implement, or review immediate feedback for server-backed UI actions. Use for optimistic updates, pending saves, autosave, undo, drag-and-drop, and offline sync when users need to distinguish a requested change from a confirmed one.
license: AGPL-3.0-only
---

# Immediate intent

Acknowledge the action immediately. Show completion only when the system responsible for the result confirms it. A card can follow the pointer into a new column while its move is still visibly pending.

## Decide what the UI can claim

Trace one action from input through the view, cache, request, and authoritative response. Identify what confirms the user's goal. An upload can finish while processing continues. A local-first editor can truthfully say “Saved on this device” before remote sync. Keep ordinary local interactions immediate.

Use the existing framework and data layer. An optimistic cache or hook can support this pattern if the UI exposes uncertainty. Check totals, badges, toasts, accessible names, and other views sharing the cache. A “Saving…” button paired with an “All changes saved” header still misleads.

## Render the user's intent

Keep the last confirmed value separate from the current draft or requested target. Associate pending work with the affected item and operation so one response cannot clear another item's progress.

| Evidence | Behavior |
| --- | --- |
| Input received | Give immediate press, placement, or editing feedback. Keep unrelated controls usable. Prevent duplicate submissions of one-shot actions. |
| Request in flight | Mark the affected change with specific feedback such as “Saving title…” or “Moving to Review…”. A visible preview can stay in place. |
| Stored locally or accepted for processing | Say “Queued on this device” or “Processing” only when that milestone is known. Track the eventual outcome. |
| Confirmed | Apply the authoritative result, including server corrections. Clear the matching pending state. Preserve newer edits. |
| Definitively rejected | Explain what failed next to the action. Restore the latest confirmed placement or selection. Keep editable input available for correction. |
| Outcome unknown | A timeout, disconnect, or local abort may follow a successful write. Show “Couldn't confirm” and provide a way to check before resubmitting. |

For overlapping edits, retries, uncertain outcomes, offline queues, or undo, follow [reconciliation and recovery](references/reconciliation.md). Respect the API's guarantees. Flag any missing guarantee that the client cannot supply.

## Keep feedback quiet and accessible

- Start work promptly. Delay only distracting indicators. [Romshark's Immediate Intent demo](https://romshark.github.io/ux-immediate-intent/) waits about 100 ms before fading in a cue and 400 ms before looping motion. Treat those as starting points. A preview that could be mistaken for success needs a pending distinction immediately.
- Cancel obsolete timers on settlement, replacement, or unmount. Let transitions reverse from their current position. Never hold back a result to finish an animation.
- Keep layout and keyboard focus stable. Convey state through text or an equivalent accessible label alongside any color or motion. For moves, offer keyboard and non-drag controls. Respect reduced motion.
- On the web, mark the updating region with `aria-busy` when useful. Announce meaningful transitions through an existing [status region](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) outside the busy subtree. Avoid announcing every keystroke, retry, or animation frame. Keep recovery actions reachable.

## Verify what users see

Hold a response open in the project's test harness. Assert the intermediate UI, including what assistive technology can perceive, before settling the request. Exercise fast success, slow success, rejection, and a lost response after commit. For repeated input, use [the race scenarios](references/reconciliation.md#test-the-boundaries). Check the final server state as well as the rendered view.

Report the confirmation signal, cases verified, and any remaining uncertainty. Measure time to first feedback separately from time to confirmation when addressing latency.
