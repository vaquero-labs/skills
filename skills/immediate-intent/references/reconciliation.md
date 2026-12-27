# Reconciliation and recovery

## Overlapping changes

For replaceable values such as a title or card position, keep three facts per affected resource.

- **Confirmed** holds the last authoritative value and its version if available.
- **Desired** holds the user's latest target, including edits made during a save.
- **In flight** identifies the submitted target, its base version, and the operation that owns its feedback.

When the API offers no ordering guarantee, serialize writes for the same resource. Keep rendering the latest target. Coalesce only replaceable values. Preserve distinct commands such as sending two messages.

After a definitive outcome, send a follow-up only if the user made a newer edit that still differs from confirmed state and is safe to submit. Avoid resending a server-normalized title or rejected payload just because the values differ. If the outcome is unknown, pause conflicting writes until reconciliation or an ordering guarantee makes them safe.

If writes run concurrently, use server-enforced ordering or version preconditions such as a strong ETag with [`If-Match`](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1). A client request ID can suppress stale rendering but cannot order server commits. On a conflict, read the current version, retain the draft, and merge or ask the user to resolve incompatible changes. Treat opaque ETags as equality checks.

**Example with serialized moves.** A card starts in Inbox. The user moves it to Review and then Done.

| Event | Confirmed | Display |
| --- | --- | --- |
| Send move to Review | Inbox | Review, pending |
| User selects Done | Inbox | Done, pending |
| Review succeeds | Review | Keep Done pending and send the move from the new version |
| Done is rejected | Review | Return to Review with an explanation and recovery action |

The first response advanced the rollback point. A blanket rollback to Inbox would undo a confirmed move. Guard error handlers, timers, cache invalidations, and `finally` cleanup as carefully as success handlers.

## Missing replies, undo, and offline work

- **Ambiguous delivery.** Look up the operation by its stable ID or reconcile against authoritative state. A stale read or a read racing an unfinished write may be inconclusive. A [202 response](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3) confirms acceptance only. If no reliable check exists, keep the uncertainty visible and offer a safe next step.
- **Retry.** Prefer desired-state writes such as “set quantity to 3” over “increment.” Guard against overwriting newer changes. For a deduplicated command, reuse the same key and payload within the server's retention window. Use a fresh identity for a different command. [Retry automatically](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) only when safe, with a finite budget and backoff. Stop on a definitive rejection or conflict. Surface unresolved work when the budget expires.
- **Undo.** Remove an unsent operation from its queue. Abort obsolete client work where useful, but once a write is dispatched, local cancellation cannot prove the server stopped it. Track the desired reversal, resolve the original outcome, and use a supported cancellation or compensating write if needed. Show “Undoing…” until confirmed. If an action is irreversible, avoid offering an undo the service cannot perform.
- **Offline.** Show “Queued” only after local persistence succeeds. If the app already queues writes, preserve operation identity, target, account scope, and base version through reload. Reconcile on resume before replaying. Expose pending and failed items. [Background sync](https://developer.mozilla.org/en-US/docs/Web/API/Background_Synchronization_API) may be unavailable, and [local storage can be evicted](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria). Avoid promising delivery on another device.

## Test the boundaries

Control server application and response delivery separately with the project's transport mock or a disposable backend. Use a controllable clock for delayed indicators. Choose the cases that match the interaction.

| Force this sequence | Verify |
| --- | --- |
| Confirm before the indicator delay, then advance the clock | No stale spinner, extra success message, or focus shift |
| Hold item A pending and act on B | B works and settles independently |
| Edit a field again while the first save runs | The draft survives the first reply and the second save remains visible |
| Deliver an obsolete success, error, or refetch last | The current view stays intact and the persisted value matches the latest accepted intent |
| Commit a command and drop its reply | No false failure or duplicate side effect. An authoritative check settles the command or uncertainty stays visible |
| A bookmark save times out, the user undoes it, and a read shows “off” before the save commits | The matching read cannot confirm undo. Keep the original write unresolved and the reversal visible |
| Undo a change before its first reply, then allow the first write to commit | The reversal reaches the server. Reload shows the restored state |
| Reject a queued edit after another device changed the record | The new version survives. The local edit remains recoverable |
| Navigate away while pending, then return | No updates to a detached view. Outstanding work is reconciled or clearly unresolved |
