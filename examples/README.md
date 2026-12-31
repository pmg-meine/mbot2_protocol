# Using the fixtures

Each [scenario](scenarios/) is a self-contained ordered array beginning on
a new channel. `from` and `to` are logical participants. Serialize only the
`message` object. Forwarded application traffic appears once, with the
client and bridge as peers. A `{"disconnect":"bridge"}` entry represents
transport loss and never goes on the wire. Timing, confirmation choices and
physical device observations are implicit in the next event.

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
| [Resume](scenarios/resume.json) | Lose a participant, rotate credentials and repeat hello |
| [Termination](scenarios/termination.json) | Leave and close |

The [standalone pairing payload](pairing.json) and all credentials are
illustrative test data. Never use them for real connections.

## Expected failures

- Reject each value in [messages](invalid/messages.json) or
  [pairing](invalid/pairing.json) against its respective root schema.
- Each [transition](invalid/transitions.json) is a forbidden ordered pair
  of upload states.
- Each [exchange](invalid/exchanges.json) specifies one replacement in a
  fresh copy of the named scenario. Replace the value at the zero-based
  JSON Pointer `path` with `value`. All messages still pass the generic
  message schema. Reject the resulting exchange during correlation, exact
  result validation or state checking.
