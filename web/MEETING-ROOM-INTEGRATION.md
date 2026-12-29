# S4 · Academic Meeting Room — integration notes for agents

## Responsibility
The live chat remains agents/chat.html, agents/chat.js and agents/chat.css. This PR changes **only web/**. The board never fetches private chat messages. The visual adapter receives state exclusively from the already authorized chat page. It has no fetch, no persistence, no write operations and no extra composer.

## Integrated in main by Roman (#18, c8758c2)
Verified in agents/chat.html after the existing chat stylesheet:
```html
<link rel="stylesheet" href="/assets/meeting-room.css">
<script defer src="/assets/meeting-room.js"></script>
```
The scripts are deferred in this order. The existing render() invokes updateRoom() after scrolling the thread, which calls:
```js
globalThis.MeetingRoomDesign?.mount(run, dialogue);
```
The accepted agents/chat.js calls updateRoom() from controls() when recipient availability changes and registers its own change listener. The adapter dispatches one change event; it must not call mount again. Equivalent hook:
```js
recipient.addEventListener("change", () => globalThis.MeetingRoomDesign?.mount(run, dialogue));
```
When access is lost, the adapter removes its panels on mount(null,null). Keep agents' existing access checks, request logic, turn IDs, messages, pending and response handling unchanged. No scripts need inline CSP exceptions.

## Visual design
Three columns: participant list, existing conversation, existing offer/resources panel with table visualization. Portraits P1–P5 correspond to supplied file numbers. Emblem in header. Selected recipient is highlighted (not a fabricated typing/presence signal). Agreement and waiting labels derive only from current pending.required/consents. No pending offer = neutral. On narrow screens list above existing chat, context below. All controls remain keyboard reachable. No third-party requests.

## Acceptance
The hooks are already present in accepted main and S5; the web PR supplies the assets without changing the route. T08–T12 full browser integration must be rechecked together with #18 and #20. Board changes in this PR enable the gated same-domain link and public C after server confirmation.
