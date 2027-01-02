# Using the fixtures

Each [scenario](scenarios/) is a self-contained ordered array beginning on
a new channel. `from` and `to` are logical participants. Serialize only the
`message` object. Forwarded application traffic appears once, with the
client and bridge as peers. A `{"disconnect":"bridge"}` entry represents
transport loss and never goes on the wire. An `endpoint` beside `message`
records the connection used for create, join or resume. Only the endpoint
inside a pairing payload goes on the wire. Timing, confirmation choices
and physical device observations are implicit in the next event.

| Scenario | What to exercise |
| --- | --- |
| [Local](scenarios/local.json) and [incompatible](scenarios/incompatible.json) | Select the shared version or reject negotiation |
| [Discovery](scenarios/discovery.json) | Scan, update, connect, disconnect and fail a later attempt |
| [Confirmed](scenarios/upload-confirmed.json) | Count UTF-8 bytes, restart, recover and observe positive run evidence |
| [Unverified](scenarios/upload-unverified.json) | Silent source, late cancel and safe duplicate request |
| [Interrupted](scenarios/upload-interrupted.json) | Lose the robot mid-transfer |
| [Cancelled](scenarios/upload-cancelled.json) and [rejected](scenarios/upload-rejected.json) | Cancel early or decline the native prompt |
| [Monitor](scenarios/monitor.json) | Subscribe to an existing program across robot reconnection |
| [Pairing](scenarios/pairing.json) | Create, renew, join, negotiate and query a remote bridge |
| [WS](scenarios/resume-ws.json) and [WSS](scenarios/resume.json) | Create, renew, join, negotiate, lose a participant, resume with rotation, repeat hello and query status |
| [Termination](scenarios/termination.json) | Leave and close |

The [WS](pairing-ws.json) and [WSS](pairing.json) payloads and all
credentials are illustrative test data. Never use them for real connections.

## Classroom v1

Use the [classroom rules](../spec/classroom.md) and [schemas](../schemas/classroom/).
All addresses and names in these cases are synthetic.

- Compact [school-v1.json](classroom/school-v1.json) to UTF-8 for one QR.
  [Selection](classroom/selection.json) gives local interface matches,
  exact SSID decisions and simulated connections as described below.
- [Browser](classroom/browser.json) and [iPad](classroom/ipad.json) are
  independent arrays of two wire messages, request then success for room A.
- [Failures](classroom/failures.json) gives a listener, optional initial
  broker/socket state, request, expected response and retry decision.
  Default to a fresh socket on a room A broker with space available.
- [Retry](classroom/retry.json) pairs each event or error code with the
  next delay in seconds before jitter. Use a fake clock and zero jitter.
  A null delay means no pending attempt.
- For [invalid schools](classroom/invalid-schools.json) parse `raw` as the
  literal QR text when present. Otherwise add or replace the member at
  `path` with `value` in a fresh school example. For [invalid registrations](classroom/invalid-registration.json)
  do the same in the named `source` exchange. Reject at schema or runtime validation.
- [Lifecycle](classroom/lifecycle.json) lists steps as
  `[action, expectedRows, expectedOnlineClients]`. Start empty. A number
  advances through that many total entries of the named hardware
  [scenario](scenarios/). A string records a successful registration,
  socket close, stale timeout, broker restart or end of failed hardware
  recovery. Only actual RPC objects go on the wire.

## Shared endpoint checks

Run these JSON cases unchanged in TypeScript, Python and Swift. Follow
the [validation rules](../spec/pairing.md) in order.

1. [Endpoints](endpoints.json) maps raw strings to expected booleans per
   role. For `browser` apply the browser schema. For `bridge` substitute the
   string into the standalone payload and apply both the pairing schema
   and literal/name checks. A true hostname result still needs DNS checks.
2. [Connections](connections.json) supplies simulated bridge DNS answers
   (`resolved` for names only), socket `peer` and `port`. Compare the address
   decision with `allowed`. Assume deployment approval and valid WSS trust
   for these cases. No network calls are needed.
3. Replay both full traces above. Only endpoint values differ. Check the
   exact advertised URL on join and the original endpoint on resume. Swap
   only the two browser endpoints and replay to test independent selection.

## Expected failures

- Reject each value in [messages](invalid/messages.json) or
  [pairing](invalid/pairing.json) against its respective root schema.
- For each [invalid join](invalid/joins.json), replay the first `steps`
  entries of the named scenario, advance the broker clock by
  `elapsedSeconds` and send the zero-based `joinIndex` request with a fresh
  ID from a new bridge connection. Expect -32012.
- Each [transition](invalid/transitions.json) is a forbidden ordered pair
  of upload states.
- Each [exchange](invalid/exchanges.json) specifies one replacement in a
  fresh copy of the named scenario. Replace the value at the zero-based
  JSON Pointer `path` with `value`. All messages still pass the generic
  message schema. Reject the resulting exchange during correlation, exact
  result validation or state checking.
