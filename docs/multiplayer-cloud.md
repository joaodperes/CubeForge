# Cloud rooms (optional Firebase relay)

The default Lab build is local-first: rooms live in `localStorage` and live changes
move between tabs with `BroadcastChannel`. That mode cannot connect two different
devices, because neither `localStorage` nor `BroadcastChannel` crosses machines.

An optional relay adds cross-device play without changing the drafting engine. The
host tab remains the authority for seats, pack order, and bot picks; Firebase only
carries the room document and the pick/draft messages between tabs. No draft logic
runs on a server.

## What is stored where

| Data | Local mode | Cloud mode |
| --- | --- | --- |
| Display name | `localStorage` | `localStorage` **and** the room document |
| Room metadata (seats, config, password hash) | `localStorage` | Firebase Realtime Database |
| Join requests | n/a | `rooms/{roomId}/joinRequests/{uid}` |
| Draft events | `BroadcastChannel` | `rooms/{roomId}/messages` |
| Pick requests | `BroadcastChannel` | `draft-event` messages; the host applies and rebroadcasts |

Draft picks are never written to `localStorage` or `sessionStorage`; in cloud mode
they are transient messages in Firebase while the draft is running.

## Architecture

- The host creates the room. The room document is written to
  `rooms/{roomId}` and mirrored to `localStorage`.
- A guest on another device opens the same site, enters the room code (and the
  password, if any), and submits a join request. The request is written to
  `joinRequests/{uid}`; the guest cannot read the room yet.
- The host sees the request in the active-room panel and approves or declines it.
  Approval adds a seat with `uid`, writes the room document, and removes the
  request. The guest's read permission appears at that moment, so the guest's
  `/rooms/{roomId}` listener receives the room.
- The host starts the draft. `draft-start` carries the seed, config, seat list, and
  pack references; each device rebuilds the same pool locally.
- Human picks travel as `pick-request` messages to the host; the host applies the
  pick and broadcasts `draft-event` messages. AI seats are picked by the host tab.
- A terminal `draft-event` finishes the draft on every device.

The room document is host-written. Guests never overwrite it; they write only their
own join request, and once the draft starts they send pick requests as messages.

## Setup (free tier)

1. Create a free project at <https://console.firebase.google.com>.
2. Add a **Web app** and copy its config values.
3. Go to **Authentication → Sign-in method** and enable **Anonymous**.
4. Go to **Realtime Database → Create database** and start in locked mode.
5. Paste the rules below into the Realtime Database **Rules** tab.
6. In `web/realtime-config.js`, set `enabled: true` and fill `apiKey`,
   `authDomain`, `databaseURL`, and `projectId` from the Firebase console.
7. Deploy the site (the existing GitHub Actions workflow does this on `main`).

No paid plan is required for this use case; the Spark/free tier covers the room
documents and message traffic of a normal draft. Quotas apply, and the app still
works in local mode if the relay is unreachable.

Password hashing uses the browser Web Crypto API, so it needs a secure context
(HTTPS, or `localhost` while developing). If it is unavailable, the room is
created without a password and the Lab says so before creation.

## Realtime Database rules

```json
{
  "rules": {
    "rooms": {
      "$roomId": {
        ".read": "auth != null && (data.child('hostUid').val() === auth.uid || data.child('members').child(auth.uid).val() !== null)",
        ".write": "auth != null && (!data.exists() || data.child('hostUid').val() === auth.uid)",
        "joinRequests": {
          "$uid": {
            ".read": "auth != null && (data.parent().parent().child('hostUid').val() === auth.uid || auth.uid === $uid)",
            ".write": "auth != null && (data.parent().parent().child('hostUid').val() === auth.uid || (auth.uid === $uid && !data.exists()))"
          }
        },
        "messages": {
          "$messageId": {
            ".read": "auth != null && (data.parent().parent().child('hostUid').val() === auth.uid || data.parent().parent().child('members').child(auth.uid).val() !== null)",
            ".write": "auth != null && (data.parent().parent().child('hostUid').val() === auth.uid || (data.parent().parent().child('members').child(auth.uid).val() !== null && (newData.child('type').val() === 'leave' || newData.child('type').val() === 'pick-request' || newData.child('type').val() === 'presence' || newData.child('type').val() === 'resync-vote')))"
          }
        }
      }
    }
  }
}
```

Notes:

- `auth` is provided by Firebase Authentication; anonymous sign-in creates a
  stable UID per browser profile.
- The room root is host-write only. Child rules grant guests narrow write access
  to their own join request, their own pick request, and `leave` messages.
- The host verifies the password hash before approving a request; the rules do not
  compare passwords, which keeps the comparison in one place.
- If you prefer no approval step, replace the join-request flow with a rule that
  lets a guest claim an empty seat while the room is in `lobby`; the client-side
  message types stay the same.

## Security and privacy

- Room documents are readable by the host and by members listed in `members`.
- Guests cannot list rooms; they need the room code (and password) from the host.
- Display names are user-provided and stored with the room; do not put sensitive
  information in them.
- The Firebase web config is publishable; the database rules are the security
  boundary. Never paste a service-account key into `realtime-config.js`.
- Anonymous sign-in does not create an account; clearing site data creates a new
  UID, which is why the host tab should stay open while a draft runs.

## Troubleshooting

When the relay is enabled but something is wrong, the Lab keeps running in
local-only mode and shows the exact reason in the Lobby. Match the message to
the fix:

| Lobby message | What to do in the Firebase console |
| --- | --- |
| `Firebase config is incomplete: … are required in web/realtime-config.js` | Fill every field in `web/realtime-config.js` (`apiKey`, `authDomain`, `databaseURL`, `projectId`) from the Web app settings and save the deployed site. |
| `Could not load https://www.gstatic.com/firebasejs/…` | The browser could not reach Google's CDN. Check network access to `www.gstatic.com` on the device running the Lab, then reload. |
| `Firebase anonymous sign-in failed; enable Anonymous sign-in…` | **Authentication → Sign-in method → Anonymous** → enable, then reload. |
| `Realtime Database denied access; check the security rules…` | **Realtime Database → Rules** tab: replace the rules with the block from this document and publish. |
| `That room code is invalid or the room is full.` (join request rejected) | Confirm the room code, and if the request was denied by the rules, re-check the rules block above. |

Each of these is also worth checking after changing the rules: rules only take
effect when published from the **Rules** tab, and a stale cached site can keep
showing old behavior — hard-reload (Ctrl/Cmd+Shift+R) once the config or rules
change. After a successful connection, the Lobby shows no relay notice and the
room panel tells you the room code is shareable across devices.

## Known limits

- The host tab must be online to create, approve joins, run bots, and finish a
  draft. Leaving a lobby room transfers hosting to another human seat when one
  exists; there is no mid-draft hand-off.
- Joining mid-draft is not supported; the room must be in `lobby`.
- Reconnecting mid-draft replays nothing; a refreshed guest tab must rejoin, and
  the host may need to restart the draft.
- Firebase RTDB does not provide a durable event log beyond what the client keeps;
  the room document is the source of truth for seats and status.
