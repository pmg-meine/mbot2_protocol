# Classroom extension v1

A classroom broker can show a teacher which simulator tabs and unpaired iPads
are present. A school QR configures the native app. A separate, optional
`classroom.register` exchange reports presence for the lifetime of a WebSocket.
Neither operation grants access to hardware or to the teacher dashboard.

[School schema](../schemas/classroom/school-v1.json) ·
[Registration schema](../schemas/classroom/registration-v1.json) ·
[Shared fixtures](../examples/README.md#classroom-v1)

## Compatibility and deployment

School profile version 1 and registration version 1 are independent integers.
Neither appears in hardware version offers. Keep JSON-RPC 2.0, hardware
[0.2.0 negotiation](versioning.md), [pairing v1](pairing.md) and WebKit
unchanged. A legacy client can start a hardware session directly. A new
client MUST allow local simulation and explicit pairing even when presence
is disabled, unavailable or unsupported.

Use the existing browser loopback and native LAN listeners. Keep the
[transport checks](architecture.md), including exact browser Origin and
Host validation, local network permissions, visible plaintext warnings,
limits and rate controls. Do not add inbound ports, scan networks, probe
alternative rooms, use multicast discovery or consult a cloud service.

Deploy the [same school](../examples/classroom/school-v1.json) on both
terminal servers. The server at `10.10.1.20` selects Computerraum A and the
server at `10.10.1.21` selects Computerraum B. Each Chrome simulator tab
contacts its own server's loopback broker. On the shared Wi-Fi the iPad
offers both rooms and connects only after the user chooses one.

## School QR and local configuration

Encode exactly **one** `mbot2-school` object as compact UTF-8 JSON in one
QR code at error correction level M. Emit literal Unicode, escape as
required by JSON and omit insignificant whitespace, BOM and trailing
newline. Limit the actual payload to **2,048 bytes**, including escapes.
Check size before decoding and before display. Reject oversize input,
never truncate, split or silently drop rooms. The limit applies per
school, including when a broker stores multiple profiles.

Apply the [wire parser](overview.md) and the closed school schema. Reject
duplicate keys at any depth, unknown types, versions or members, invalid
Unicode, incomplete data and ambiguous mappings. Dispatch on the exact
`type`. A school QR cannot be used as `mbot2-pairing` or vice versa.
Never encode a whole broker configuration, Wi-Fi passwords, dashboard
URLs or secrets, keys, session IDs, pairing or resume credentials.

| Field | Requirements |
| --- | --- |
| `type`, `version` | `"mbot2-school"`, integer `1` |
| `id` | Stable, case-sensitive school ID, 1–64 ASCII letters, digits, underscores or hyphens |
| `name` | Display name of 1–128 Unicode scalar values, nonblank, no C0/C1 controls or DEL |
| `wifi_ssids` | 1–32 distinct, nonblank text SSIDs, same control restrictions, each 1–32 **UTF-8 bytes** |
| `classrooms` | 1–32 objects with exactly `id`, `name` and `broker`. Room IDs and names follow the school field rules. `broker` is the complete native endpoint |

IDs survive renames and address changes. Require unique school IDs across
a configuration list and unique room IDs within each school. Compare
`(schoolId, roomId)` exactly. Reject two rooms within a school using the
same host and port, even across schemes. Compare DNS names ignoring ASCII
case and IPs numerically after unmapping IPv4. Disambiguate repeated
display names with IDs. JSON Schema alone cannot enforce byte counts,
uniqueness by ID, address policy, permissions or user approval.

### Addresses and trust

Apply [bridge endpoint validation](pairing.md#endpoint-syntax) to every
room before import. School routing is LAN-only **even for WSS**. Allow only
private IPv4 and unique local IPv6 as listed in [bridge destinations](pairing.md#bridge-destinations).
Names require fresh, nonempty, exclusively permitted answers before use.
Use configured unicast resolution or local records. Never initiate multicast
discovery. Pin the checked destination and verify actual peer IP and port
on each connection. Fail closed if these checks cannot be made. For WSS
verify the chain and the original hostname or IP. Never redirect, change
the advertised endpoint or downgrade after failure.

Review the school name, SSIDs, every room and actual URL locally before
saving or replacing a profile. No DNS lookup or connection during scanning
or preview. Explicit approval is required, including opt-in for trusted LAN
WS by the operator and user. Display **Unencrypted** before and during WS
use. An observer can read or alter plaintext registration, spoof room
information or manipulate traffic. Prefer WSS on shared networks. Neither
an SSID, a QR, a private address nor a successful registration authenticates
a person or authorizes robot access.

Keep approved profiles locally. A rescan of the same school ID offers an
atomic replacement after review. Refusal preserves the previous profile.
Support removal. Invalidate outdated choices, sockets, timers and pending
attempts on removal or replacement. Never carry hardware credentials into
a different room.

### Selecting a room

- **Broker.** An optional nonempty configuration list holds complete profiles
  (school schema `#/$defs/profiles`). Omit the list for standalone use.
  At startup compare normalized endpoint IPs with assigned local unicast
  interface IPs by exact equality. Ignore wildcard and loopback addresses,
  deduplicate matches by school and room, and use only validated addresses
  for DNS names. One match selects that room. Zero matches leaves a visible
  standalone state. Multiple matches require explicit operator selection
  or a headless override from the matches. Never guess. Bind the native
  listener to the selected local address and port and advertise the exact
  configured URL. Reject conflicting binds, transport settings or unsafe
  overrides. Do not silently expose other interfaces. Keep the loopback
  listener independent. Presence works without a dashboard.
- **Browser.** One automatic attempt per active standalone simulator tab,
  defaulting to `ws://127.0.0.1:8765`. The broker supplies school and room.
  No profile, SSID, LAN lookup or room chooser is required. Suppress this
  path in the embedded WebKit client. The native app owns iPad presence.
  Cancel automatic work on route exit, page teardown or explicit opt-out.
- **iPad.** Check the current SSID locally on activation and network change.
  Match exact UTF-8 bytes without trimming, case folding, Unicode normalization
  or substring matching. No match or no profile means no automatic traffic.
  Resolve overlapping matches by explicit school selection. Ask for the room
  or allow opt-out before connecting. Offer manual selection if SSID access
  is unavailable, without repeated prompts or bypassing denied network
  permission. Retain the selection only for this school session. Suspend
  in background, revalidate on return and before retries. Allow room change
  and exit. Clear selection on confirmed departure or session end.

## Registration exchange

On a fresh dedicated socket send exactly one `classroom.register` request
as the first application message. Use the [wire profile](overview.md),
including the 4,096-byte bootstrap ceiling in each direction and request
ID rules. Dispatch this method and its correlated response to the
registration schema separately from hardware [message.json](../schemas/message.json).
Only the following parameter objects are valid.

| Listener | Parameters |
| --- | --- |
| Browser loopback | `{"version":1,"kind":"browser"}` |
| Native LAN | `{"version":1,"kind":"ipad","schoolId":"school-demo","roomId":"room-a"}` for the selected example room |

The broker MUST validate the listener, version and selected classroom.
Both iPad IDs must match. Atomically reserve a bounded in-memory presence
entry, cancel the unbound handshake timeout and reply with the same RPC
ID. Return exactly `version`, `schoolId`, `roomId` and `roomName` from the
selected configuration. See the [browser exchange](../examples/classroom/browser.json)
and [iPad exchange](../examples/classroom/ipad.json).

Validate the whole response, correlation and exact version before showing
success. Validate both returned IDs and the display name. The iPad MUST
also compare both IDs with its selection. The browser learns the IDs from
the validated result. Render names as inert text. A mismatch or malformed
response closes the socket and stops automatic attempts until corrected.

A registered socket permits only WebSocket control frames. No heartbeat
RPC, further registration, peer routing, session calls, robot operations,
roster access or dashboard privileges. Never forward registration. No
hardware slot, credentials or stable participant ID are allocated. Do not
send SSIDs, location, personal or device identifiers, source, output or
simulation data. Keep profile contents and secrets out of diagnostics.
Authenticate the read-only dashboard separately.

### Errors and retry

Use correlated JSON-RPC errors with a short, non-sensitive `message`.
Use the numeric `code` for decisions. After a rejection close the presence
socket and discard its entry. Never change roles on the socket. For
uncorrelatable parse or envelope failures use the [wire rules](overview.md).

| Code | Condition | Automatic retry |
| --- | --- | --- |
| -32601 | Older broker does not implement the method | Stop |
| -32600, -32602 | Invalid envelope or malformed parameters | Stop |
| -32001 | Unsupported integer registration version | Stop |
| -32014 | Wrong listener or forbidden operation on a presence socket | Stop |
| -32018 | Second registration with a fresh request ID, or registration after hardware binding | Stop |
| -32021 | School or room mismatch | Stop until corrected |
| -32022 | No selected classroom or temporarily unavailable | Retry |
| -32017 | Capacity or rate limit | Retry with backoff |
| -32603 | Transient internal failure | Retry with backoff |

Codes -32021 and -32022 are local to classroom v1. The hardware error
set is unchanged. A rejected registration on a hardware connection MUST
leave its binding intact. Apply duplicate RPC ID handling before dispatch.
Reject unsupported versions before allocating presence. Do not disclose
the configured room on a mismatch. A legacy broker may reject the first
method or close before replying. Treat an explicit incompatibility as
terminal. An unexplained disconnect follows bounded backoff. Never probe
compatibility by creating a hardware session.

For transient loss, timeout or late startup, attempt immediately, then wait
2 s, 5 s, 10 s and 15 s between attempts, repeating 15 s with independent
jitter (reference ±10% on nonzero delays). Allow only one live attempt and one retry timer
per participant. Reset after a successful registration. Use a fresh socket
for each retry. Keep editing and simulation running. Stop on opt-out,
permission denial, trust failure, wrong room or known incompatibility until
explicit retry or correction. Do not repeatedly prompt. Bound the initial
response wait (reference 10 s).

## Lifecycle and teacher counts

| Current state | Event | Required action and next state |
| --- | --- | --- |
| Inactive | Eligible simulator tab or approved iPad room | Connect and register → pending |
| Pending | Valid success | Show room → present |
| Pending or present | Transient failure | Close, remove presence and back off → pending if still eligible |
| Pending or present | Leave, teardown, room change or permanent failure | Cancel attempts and close → inactive |
| Inactive, pending or present | Explicit hardware intent | Cancel presence and close its socket first → pairing on a fresh socket |
| Pairing | Successful join | Continue the existing hello and hardware flow → paired |
| Pairing or paired | Unexpected loss | Suspend presence throughout the existing [recovery window](broker.md#recovery-and-expiry) → recovering |
| Recovering | Valid hardware resume | Rotate credentials and repeat hello when paired → hardware only |
| Hardware or recovering | Cancellation, leave, close, expiry or terminal recovery failure | Release the affected role and discard obsolete state → register anew only if eligible |

Use WebSocket Ping/Pong for liveness. The broker MUST bound stale entry
retention. Send a Ping at least every 20 s and close and remove a socket
without a matching Pong within 10 s. Remove on close immediately. A
registered idle socket answering Pings survives the handshake timeout.
On restart clear presence. Existing hardware recovery takes precedence.
Once the old session is lost, only presence can return automatically.
Never recreate authorization, pair automatically or replay commands.

Track rows by live connection generation and hardware session, never IP.
Each unpaired registration is one row and one client. Each waiting hardware
session is a distinct row. A paired session is **one row with two clients**,
including legacy participants. Count online clients only, retaining the
session row and marking offline roles during grace. Dashboard viewers are
separate. Two tabs sharing loopback remain distinct.

Cancel superseded work and ignore late callbacks. Remove by generation
so an old close cannot erase a newer entry. A lost close or delayed handshake
can briefly leave a stale row or a gap during handoff. Bound overlap by
liveness cleanup. Without persistent identifiers the broker cannot safely
merge rows by address. Keep one connection per participant in steady state.
